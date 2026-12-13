"""Wall-occluded player sight and remembered terrain."""

from __future__ import annotations

import ctypes
import math
import re
from functools import lru_cache
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from light_texture import draw_world_texture, make_light_texture
from point_light import Occluder, projected_shadow, rasterize_polygon
from systems.collision import AABB

if TYPE_CHECKING:
    from stages.tile_map import TileMap


def _rasterize_convex(points: tuple[tuple[float, float], ...], rows: list[int], width: int) -> None:
    """Fill a convex polygon with the same pixel-center rule as `rasterize_polygon`.

    A convex outline crosses each scanline exactly twice, so the crossings can be
    collected edge by edge instead of testing every edge on every scanline.
    """
    height = len(rows)
    rising: list[float | None] = [None] * height
    falling: list[float | None] = [None] * height
    start, stop = height, 0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        if y0 == y1:
            continue
        if y0 > y1:
            x0, x1, y0, y1 = x1, x0, y1, y0
            crossings = falling
        else:
            crossings = rising
        slope = (x1 - x0) / (y1 - y0)
        first, last = max(0, math.ceil(y0 - 0.5)), min(height, math.ceil(y1 - 0.5))
        start, stop = min(start, first), max(stop, last)
        for row in range(first, last):
            crossings[row] = x0 + (row + 0.5 - y0) * slope
    for row in range(start, stop):
        x0, x1 = rising[row], falling[row]
        if x0 is None or x1 is None:
            continue
        if x0 > x1:
            x0, x1 = x1, x0
        low, high = max(0, math.ceil(x0 - 0.5)), min(width - 1, math.floor(x1 - 0.5))
        if low <= high:
            rows[row] |= ((1 << (high - low + 1)) - 1) << low


class PlayerVision:
    SAMPLE_SIZE = 3
    VISIBLE_FEATHER = 12
    MEMORY_FEATHER = 8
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
        self._radius_x = math.floor(self.RANGE * self._sx)
        self._radius_y = math.floor(self.RANGE * self._sy)
        self._circle_spans = tuple(
            math.floor(math.sqrt(max(0, self.RANGE ** 2 - (dy / self._sy) ** 2)) * self._sx)
            for dy in range(-self._radius_y, self._radius_y + 1)
        )
        doors = [tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.DOOR)]
        self._walls = self._wall_casters(tile_map)
        self._closed = self._walls + tuple(Occluder(bounds, 63) for bounds in doors)
        self._closed_barriers = tuple(
            tile_map.bounds_for_tile(tile) for tile in tile_map._find_tiles(tile_map.SLIDING_WALL)
        )
        self._barrier_bounds: tuple[AABB, ...] = ()
        self._barrier_casters: tuple[Occluder, ...] = ()
        self._barrier_rows: list[int] = []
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
        # Reveal the full wall footprint so the floor mask does not cut off a front billboard.
        self._face_steps = round(tile_map.tile_size * self._sx)
        # Rows a feathered edge can reach from a changed sight or memory row.
        self._feather_reach = max(math.ceil(width * self._sx)
                                  for width in (self.MEMORY_FEATHER, self.VISIBLE_FEATHER))
        self._sight_rows = range(0)
        self._shade_layers: tuple[tuple[int, list[int]], ...] = ()
        self._origin: tuple[int, int, bool, tuple[AABB, ...]] | None = None
        self._pixels = bytearray((*self.FOG_COLOR, 255)) * (self._width * self._height)
        self._buffer = (ctypes.c_ubyte * len(self._pixels)).from_buffer(self._pixels)
        self._fading: dict[tuple[int, int], int] = {}
        self._texture: pico2d.Image | None = None
        # Half-open (left, top, right, bottom) texture coordinates pending upload.
        self._dirty_bounds: tuple[int, int, int, int] | None = None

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
        self._advance_fades(step)

    @staticmethod
    @lru_cache(maxsize=64)
    def _fade_table(step: int, target: int) -> bytes:
        return bytes(max(alpha - step, target) if alpha > target else min(alpha + step, target)
                     for alpha in range(256))

    def _advance_fades(self, step: int) -> None:
        if not self._fading:
            return
        top, bottom = self._height, 0
        columns = 0
        # Apply the same fade to a run of alpha bytes in one slice operation.
        for (row, target), remaining in tuple(self._fading.items()):
            columns |= remaining
            if row < top:
                top = row
            if row >= bottom:
                bottom = row + 1
            table = self._fade_table(step, target)
            row_start = row * self._width * 4 + 3
            pending = 0
            while remaining:
                column = (remaining & -remaining).bit_length() - 1
                shifted = remaining >> column
                length = (shifted ^ (shifted + 1)).bit_length() - 1
                run = ((1 << length) - 1) << column
                remaining ^= run
                start = row_start + column * 4
                region = slice(start, start + length * 4, 4)
                alpha = self._pixels[region].translate(table)
                self._pixels[region] = alpha
                if alpha.count(target) != length:
                    pending |= run
            if pending:
                self._fading[row, target] = pending
            else:
                del self._fading[row, target]
        left, right = (columns & -columns).bit_length() - 1, columns.bit_length()
        if self._dirty_bounds is not None:
            old_left, old_top, old_right, old_bottom = self._dirty_bounds
            left, top = min(left, old_left), min(top, old_top)
            right, bottom = max(right, old_right), max(bottom, old_bottom)
        self._dirty_bounds = left, top, right, bottom

    def _update_mask(self, column: int, row: int, door_open: bool, barriers: tuple[AABB, ...]) -> None:
        x, y = (column + 0.5) / self._sx, self._world_height - (row + 0.5) / self._sy
        reach = self.RANGE
        radius_x, radius_y = self._radius_x, self._radius_y
        top, bottom = max(0, row - radius_y), min(self._height, row + radius_y + 1)
        start, stop = max(0, column - radius_x), min(self._width, column + radius_x + 1)
        blocked = [0] * (bottom - top)
        if barriers != self._barrier_bounds:
            self._barrier_bounds = barriers
            self._barrier_casters = tuple(Occluder(bounds, 63) for bounds in barriers)
            self._barrier_rows = self._solid_rows(self._barrier_casters) if barriers else []
        for caster in (self._walls if door_open else self._closed) + self._barrier_casters:
            left, right, lower, upper = caster.bounds
            dx, dy = max(0, left - x, x - right), max(0, lower - y, y - upper)
            if dx * dx + dy * dy <= reach * reach:
                polygon = projected_shadow(x, y, 64, caster)
                local = tuple((px * self._sx - start, (self._world_height - py) * self._sy - top)
                              for px, py in polygon)
                _rasterize_convex(local, blocked, stop - start)

        visible = [0] * self._height
        for sample_row in range(top, bottom):
            span = self._circle_spans[sample_row - row + radius_y]
            left, right = max(0, column - span), min(self._width - 1, column + span)
            if left <= right:
                radius_bits = ((1 << (right - left + 1)) - 1) << left
                visible[sample_row] = radius_bits & ~(blocked[sample_row - top] << start)

        # Reveal the face of a blocking wall, while keeping the space beyond occluded.
        # Each step grows sight by at most one row, so only nearby rows can change.
        steps = self._face_steps
        lower, upper = max(0, top - steps), min(self._height, bottom + steps)
        wall_rows = (self._wall_rows if door_open else self._closed_rows)[lower:upper]
        if self._barrier_rows:
            movable = self._barrier_rows[lower:upper]
            wall_rows = [fixed | extra for fixed, extra in zip(wall_rows, movable)]
        window = visible[lower:upper]
        for _ in range(steps):
            expanded = [
                bits | (wall & (above | below | bits << 1 | bits >> 1))
                for wall, above, bits, below in zip(wall_rows, [0] + window, window, window[1:] + [0])
            ]
            if expanded == window:
                break
            window = expanded
        visible[lower:upper] = window
        seen = self._seen
        for sample_row, bits in enumerate(window, lower):
            seen[sample_row] |= bits
        previous = self._sight_rows
        self._sight_rows = range(lower, upper)
        old_visible = self._visible
        self._visible = visible
        if previous:
            lower, upper = min(lower, previous.start), max(upper, previous.stop)
        # A moving sight radius can leave the same rows visible behind nearby walls.
        while lower < upper and old_visible[lower] == visible[lower]:
            lower += 1
        while lower < upper and old_visible[upper - 1] == visible[upper - 1]:
            upper -= 1
        if lower < upper:
            self._update_shading(range(lower, upper))

    @staticmethod
    def _inset(rows: list[int]) -> list[int]:
        """Move the display edge inwards by one cell, including at diagonals."""
        horizontal = [row & (row << 1) & (row >> 1) for row in rows]
        return [0] + [
            previous & current & next_row
            for previous, current, next_row in zip(horizontal, horizontal[1:], horizontal[2:])
        ] + [0]

    def _update_shading(self, rows: range | None = None) -> None:
        """Refresh fade targets for rows whose sight or memory may have changed."""
        reach = self._feather_reach
        if rows is None:
            first, last = 0, self._height
        else:
            first, last = max(0, rows.start - reach), min(self._height, rows.stop + reach)
        # Feathering reads `reach` rows to each side. A margin keeps the slice ends,
        # which `_inset` clears, out of the rows written back.
        start, stop = max(0, first - reach), min(self._height, last + reach)
        offset = first - start
        # Contract each mask so the alpha ramp stays inside the revealed area.
        bands = sorted(
            self._feather(self._seen[start:stop], self.MEMORY_FEATHER, self.MEMORY_ALPHA)
            + self._feather(self._visible[start:stop], self.VISIBLE_FEATHER, 0),
            key=lambda layer: -layer[0],
        )
        layers: list[tuple[int, list[int]]] = []
        for alpha, mask in bands:
            if layers and alpha == layers[-1][0]:
                # Rounding can give a memory band and a sight band the same opacity.
                layers[-1] = alpha, [a | b for a, b in zip(layers[-1][1], mask)]
            else:
                layers.append((alpha, mask))
        if not self._shade_layers:
            self._shade_layers = tuple((alpha, [0] * self._height) for alpha, _ in layers)
        previous = self._shade_layers
        for row in range(first, last):
            local = row - start
            changed = 0
            for (_, old), (_, new) in zip(previous, layers):
                changed |= old[row] ^ new[local]
            if not changed:
                continue
            unassigned = changed
            for alpha, mask in reversed(layers):
                # The clearest layer wins where current sight overlaps memory.
                affected = unassigned & mask[local]
                unassigned ^= affected
                key = row, alpha
                current = self._fading.get(key, 0)
                if affected or current & changed:
                    pending = (current & ~changed) | affected
                    if pending:
                        self._fading[key] = pending
                    else:
                        del self._fading[key]
        for (_, stored), (_, mask) in zip(previous, layers):
            stored[first:last] = mask[offset:offset + last - first]

    def _feather(self, rows: list[int], width: int, inner_alpha: int) -> list[tuple[int, list[int]]]:
        """Sample cubic Hermite interpolation at each band's center."""
        bands = math.ceil(width * self._sx)
        layers = []
        for band in range(bands):
            t = (band + 0.5) / bands
            weight = t * t * (3 - 2 * t)
            layers.append((round(255 + (inner_alpha - 255) * weight), rows))
            rows = self._inset(rows)
        layers.append((inner_alpha, rows))
        return layers

    def draw(self, camera: Camera) -> None:
        if self._texture is None:
            self._texture = make_light_texture(self._width, self._height, self._buffer,
                                               sdl.SDL_BLENDMODE_BLEND)
        elif self._dirty_bounds is not None:
            left, top, right, bottom = self._dirty_bounds
            pitch = self._width * 4
            rect = sdl.SDL_Rect(left, top, right - left, bottom - top)
            pixels = ctypes.c_void_p(ctypes.addressof(self._buffer) + top * pitch + left * 4)
            if sdl.SDL_UpdateTexture(self._texture.texture, ctypes.byref(rect), pixels, pitch) != 0:
                raise RuntimeError("Unable to update the player vision mask.")
        self._dirty_bounds = None
        draw_world_texture(self._texture, camera, self._world_width, self._world_height)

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
