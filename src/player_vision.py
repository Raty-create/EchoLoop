"""Wall-occluded player sight and remembered terrain for the coolant plant."""

from __future__ import annotations

import ctypes
import math
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from light_texture import make_light_texture
from point_light import Occluder, projected_shadow, rasterize_polygon

if TYPE_CHECKING:
    from stages.tile_map import TileMap


class PlayerVision:
    SAMPLE_SIZE = 8
    RANGE = 290
    MEMORY_ALPHA = 158
    FADE_SECONDS = 0.23
    FOG_COLOR = (8, 14, 23)

    def __init__(self, tile_map: TileMap) -> None:
        self._map = tile_map
        self._world_width = tile_map.width * tile_map.tile_size
        self._world_height = tile_map.height * tile_map.tile_size
        self._width = math.ceil(self._world_width / self.SAMPLE_SIZE)
        self._height = math.ceil(self._world_height / self.SAMPLE_SIZE)
        self._sx, self._sy = self._width / self._world_width, self._height / self._world_height
        walls = [tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.WALL)]
        doors = [tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.DOOR)]
        self._walls = tuple(Occluder(bounds, 63) for bounds in walls)
        self._closed = self._walls + tuple(Occluder(bounds, 63) for bounds in doors)
        self._wall_rows = self._solid_rows(self._walls)
        self._closed_rows = self._solid_rows(self._closed)
        self._visible = [0] * self._height
        self._seen = [0] * self._height
        self._origin: tuple[int, int, bool] | None = None
        self._pixels = bytearray((*self.FOG_COLOR, 255)) * (self._width * self._height)
        self._buffer = (ctypes.c_ubyte * len(self._pixels)).from_buffer(self._pixels)
        self._fading: dict[int, int] = {}
        self._texture: pico2d.Image | None = None
        self._dirty = True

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

    def update(self, x: float, y: float, door_open: bool, delta_time: float = 0.0) -> None:
        column, row = self._cell(x, y)
        origin = column, row, door_open
        if origin != self._origin:
            self._origin = origin
            self._update_mask(column, row, door_open)

        step = 255 if delta_time == 0 else max(1, round(255 * delta_time / self.FADE_SECONDS))
        for index, target in tuple(self._fading.items()):
            alpha = self._pixels[index]
            self._pixels[index] = max(alpha - step, target) if alpha > target else min(alpha + step, target)
            if self._pixels[index] == target:
                del self._fading[index]
            self._dirty = True

    def _update_mask(self, column: int, row: int, door_open: bool) -> None:
        x, y = (column + 0.5) / self._sx, self._world_height - (row + 0.5) / self._sy
        blocked = [0] * self._height
        reach = self.RANGE
        for caster in self._walls if door_open else self._closed:
            left, right, bottom, top = caster.bounds
            if left <= x + reach and x - reach <= right and bottom <= y + reach and y - reach <= top:
                self._mark_polygon(projected_shadow(x, y, 64, caster), blocked)

        visible = [0] * self._height
        radius_y = math.floor(reach * self._sy)
        for sample_row in range(max(0, row - radius_y), min(self._height, row + radius_y + 1)):
            dy = (sample_row - row) / self._sy
            span = math.floor(math.sqrt(max(0, reach * reach - dy * dy)) * self._sx)
            left, right = max(0, column - span), min(self._width - 1, column + span)
            if left <= right:
                visible[sample_row] = (((1 << (right - left + 1)) - 1) << left) & ~blocked[sample_row]

        # Reveal the face of a blocking wall, while keeping the space beyond occluded.
        wall_rows = self._wall_rows if door_open else self._closed_rows
        for _ in range(3):
            previous = visible
            visible = []
            for sample_row, bits in enumerate(previous):
                adjacent = previous[sample_row - 1] if sample_row else 0
                if sample_row + 1 < self._height:
                    adjacent |= previous[sample_row + 1]
                visible.append(bits | (wall_rows[sample_row] & (adjacent | bits << 1 | bits >> 1)))
        for sample_row, bits in enumerate(visible):
            self._seen[sample_row] |= bits
            changed = bits ^ self._visible[sample_row]
            while changed:
                bit = changed & -changed
                index = (sample_row * self._width + bit.bit_length() - 1) * 4 + 3
                self._fading[index] = 0 if bits & bit else self.MEMORY_ALPHA
                changed ^= bit
        self._visible = visible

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

    def draw_remembered_controls(self, camera: Camera, tiles: tuple[tuple[int, int], ...]) -> None:
        for tile in tiles:
            x, y = self._map.position_for_tile(tile)
            if self.is_visible(x, y) or not self.is_explored(x, y):
                continue
            sx, sy = camera.world_to_screen(x, y)
            r = self._map.tile_size * 0.15
            # Thin brackets leave the terrain and the object's silhouette visible.
            for a, b in ((sx - r, sx - r * 0.45), (sx + r * 0.45, sx + r)):
                pico2d.draw_rectangle(a, sy - r, b, sy - r, 108, 145, 158)
                pico2d.draw_rectangle(a, sy + r, b, sy + r, 108, 145, 158)
