"""Wall-occluded player sight and remembered terrain."""

from __future__ import annotations

import ctypes
import math
import re
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from light_texture import make_light_texture
from point_light import Occluder, projected_shadow, rasterize_polygon
from systems.collision import AABB

if TYPE_CHECKING:
    from stages.tile_map import TileMap


class PlayerVision:
    SAMPLE_SIZE = 4
    RANGE = 290
    MEMORY_ALPHA = 158
    WALL_FACE_WIDTH = 24
    FADE_SECONDS = 0.23
    FOG_COLOR = (8, 14, 23)

    def __init__(self, tile_map: TileMap) -> None:
        self._map = tile_map
        self._world_width = tile_map.width * tile_map.tile_size
        self._world_height = tile_map.height * tile_map.tile_size
        # Stage 1's raised walls need their full footprint exposed so a
        # billboard in front of the wall is not cut off by the floor mask.
        self._wall_face_width = tile_map.tile_size if tile_map.zone_style == 0 else self.WALL_FACE_WIDTH
        self._width = math.ceil(self._world_width / self.SAMPLE_SIZE)
        self._height = math.ceil(self._world_height / self.SAMPLE_SIZE)
        self._sx, self._sy = self._width / self._world_width, self._height / self._world_height
        doors = [tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.DOOR)]
        self._walls = self._wall_casters(tile_map)
        self._closed = self._walls + tuple(Occluder(bounds, 63) for bounds in doors)
        self._closed_barriers = tuple(
            tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.SLIDING_WALL)
        )
        self._controls = tuple(
            tile for marker in (
                *tile_map.SWITCH_TILES, tile_map.DOOR, tile_map.SLIDING_WALL,
            )
            for tile in tile_map._find_tiles(marker)
        )
        self._wall_rows = self._solid_rows(self._walls)
        self._closed_rows = self._solid_rows(self._closed)
        self._visible = [0] * self._height
        self._seen = [0] * self._height
        self._shade_layers: tuple[tuple[int, list[int]], ...] = ()
        self._origin: tuple[int, int, bool, tuple[AABB, ...]] | None = None
        self._pixels = bytearray((*self.FOG_COLOR, 255)) * (self._width * self._height)
        self._buffer = (ctypes.c_ubyte * len(self._pixels)).from_buffer(self._pixels)
        self._fading: dict[int, int] = {}
        self._texture: pico2d.Image | None = None
        self._dirty = True

    @staticmethod
    def _wall_casters(tile_map: TileMap) -> tuple[Occluder, ...]:
        """Merge continuous sections before projecting their visibility shadows."""
        spans: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for row, tiles in enumerate(tile_map.rows):
            for wall in re.finditer(r"#+", tiles):
                runs = spans.setdefault(wall.span(), [])
                if runs and runs[-1][1] == row:
                    runs[-1] = runs[-1][0], row + 1
                else:
                    runs.append((row, row + 1))
        size = tile_map.tile_size
        return tuple(
            Occluder((left * size, right * size, (tile_map.height - end) * size,
                      (tile_map.height - start) * size), 63)
            for (left, right), runs in spans.items() for start, end in runs
        )

    def _solid_rows(self, casters: tuple[Occluder, ...]) -> list[int]:
        rows = [0] * self._height
        for caster in casters:
            left, right, bottom, top = caster.bounds
            self._mark_polygon(((left, bottom), (right, bottom), (right, top), (left, top)), rows)
        return rows

    def _mark_polygon(self, polygon: tuple[tuple[float, float], ...], rows: list[int]) -> None:
        rasterize_polygon(tuple((x * self._sx, (self._world_height - y) * self._sy)
                                for x, y in polygon), rows, self._width)

    def _cell(self, x: float, y: float) -> tuple[int, int]:
        return math.floor(x * self._sx), math.floor((self._world_height - y) * self._sy)

    def is_visible(self, x: float, y: float) -> bool:
        column, row = self._cell(x, y)
        return (0 <= column < self._width and 0 <= row < self._height
                and bool(self._visible[row] & (1 << column)))

    def is_explored(self, x: float, y: float) -> bool:
        column, row = self._cell(x, y)
        return (0 <= column < self._width and 0 <= row < self._height
                and bool(self._seen[row] & (1 << column)))

    def update(
        self, x: float, y: float, door_open: bool, delta_time: float = 0.0, *,
        barriers: tuple[AABB, ...] | None = None,
    ) -> None:
        column, row = self._cell(x, y)
        bounds = self._closed_barriers if barriers is None else barriers
        origin = column, row, door_open, bounds
        if origin != self._origin:
            self._origin = origin
            self._update_mask(column, row, door_open, bounds)

        step = 255 if delta_time == 0 else max(1, round(255 * delta_time / self.FADE_SECONDS))
        for index, target in tuple(self._fading.items()):
            alpha = self._pixels[index]
            self._pixels[index] = max(alpha - step, target) if alpha > target else min(alpha + step, target)
            if self._pixels[index] == target:
                del self._fading[index]
            self._dirty = True

    def _update_mask(self, column: int, row: int, door_open: bool, barriers: tuple[AABB, ...]) -> None:
        x, y = (column + 0.5) / self._sx, self._world_height - (row + 0.5) / self._sy
        reach = self.RANGE
        radius_x, radius_y = math.floor(reach * self._sx), math.floor(reach * self._sy)
        top, bottom = max(0, row - radius_y), min(self._height, row + radius_y + 1)
        start, stop = max(0, column - radius_x), min(self._width, column + radius_x + 1)
        blocked = [0] * (bottom - top)
        moving = tuple(Occluder(bounds, 63) for bounds in barriers)
        for caster in (self._walls if door_open else self._closed) + moving:
            left, right, lower, upper = caster.bounds
            dx, dy = max(0, left - x, x - right), max(0, lower - y, y - upper)
            if dx * dx + dy * dy <= reach * reach:
                polygon = projected_shadow(x, y, 64, caster)
                local = tuple((px * self._sx - start, (self._world_height - py) * self._sy - top)
                              for px, py in polygon)
                rasterize_polygon(local, blocked, stop - start)

        visible = [0] * self._height
        for sample_row in range(top, bottom):
            dy = (sample_row - row) / self._sy
            span = math.floor(math.sqrt(max(0, reach * reach - dy * dy)) * self._sx)
            left, right = max(0, column - span), min(self._width - 1, column + span)
            if left <= right:
                radius_bits = ((1 << (right - left + 1)) - 1) << left
                visible[sample_row] = radius_bits & ~(blocked[sample_row - top] << start)

        # Reveal the face of a blocking wall, while keeping the space beyond occluded.
        wall_rows = self._wall_rows if door_open else self._closed_rows
        if moving:
            wall_rows = [fixed | movable for fixed, movable in zip(wall_rows, self._solid_rows(moving))]
        for _ in range(round(self._wall_face_width * self._sx)):
            previous = visible
            visible = []
            for sample_row, bits in enumerate(previous):
                adjacent = previous[sample_row - 1] if sample_row else 0
                if sample_row + 1 < self._height:
                    adjacent |= previous[sample_row + 1]
                visible.append(bits | (wall_rows[sample_row] & (adjacent | bits << 1 | bits >> 1)))
        self._seen = [seen | current for seen, current in zip(self._seen, visible)]
        self._visible = visible
        self._update_shading()

    @staticmethod
    def _inset(rows: list[int]) -> list[int]:
        """Move the display edge inwards by one cell, including at diagonals."""
        horizontal = [row & (row << 1) & (row >> 1) for row in rows]
        return [0] + [
            previous & current & next_row
            for previous, current, next_row in zip(horizontal, horizontal[1:], horizontal[2:])
        ] + [0]

    def _update_shading(self) -> None:
        # Feather inward so unobserved pixels never become visible through a wall.
        memory_inner = self._inset(self._seen)
        visible_inner = self._inset(self._visible)
        visible_middle = self._inset(visible_inner)
        layers = (
            (218, self._seen),
            (184, memory_inner),
            (self.MEMORY_ALPHA, self._inset(memory_inner)),
            (172, [visible & ~inner for visible, inner in zip(self._visible, memory_inner)]),
            (124, [visible & inner for visible, inner in zip(self._visible, memory_inner)]),
            (78, visible_inner),
            (31, visible_middle),
            (0, self._inset(visible_middle)),
        )
        previous = self._shade_layers or tuple((alpha, [0] * self._height) for alpha, _ in layers)
        for row in range(self._height):
            changed = 0
            for (_, old), (_, new) in zip(previous, layers):
                changed |= old[row] ^ new[row]
            while changed:
                bit = changed & -changed
                index = (row * self._width + bit.bit_length() - 1) * 4 + 3
                for alpha, mask in reversed(layers):
                    if mask[row] & bit:
                        self._fading[index] = alpha
                        break
                changed ^= bit
        self._shade_layers = layers

    def draw(self, camera: Camera) -> None:
        if self._texture is None:
            self._texture = make_light_texture(self._width, self._height, self._buffer,
                                               sdl.SDL_BLENDMODE_BLEND)
        elif self._dirty:
            if sdl.SDL_UpdateTexture(self._texture.texture, None, self._buffer, self._width * 4) != 0:
                raise RuntimeError("Unable to update the player vision mask.")
        self._dirty = False
        x, y = camera.world_to_screen(self._world_width / 2, self._world_height / 2)
        self._texture.draw(x, y, self._world_width, self._world_height)

    def draw_remembered_controls(self, camera: Camera) -> None:
        for tile in self._controls:
            x, y = self._map.position_for_tile(tile)
            if self.is_visible(x, y) or not self.is_explored(x, y):
                continue
            sx, sy = camera.world_to_screen(x, y)
            r = self._map.tile_size * 0.15
            # Thin brackets leave the terrain and the object's silhouette visible.
            for a, b in ((sx - r, sx - r * 0.45), (sx + r * 0.45, sx + r)):
                pico2d.draw_rectangle(a, sy - r, b, sy - r, 108, 145, 158)
                pico2d.draw_rectangle(a, sy + r, b, sy + r, 108, 145, 158)
