"""Low-resolution point lights with height-aware static and moving occluders."""

from __future__ import annotations

import ctypes
from collections.abc import Iterable
from dataclasses import dataclass
from math import ceil, floor
from typing import Protocol

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from light_texture import make_light_texture
from shadow_shapes import Point, Polygon, project_point
from systems.collision import AABB


@dataclass(frozen=True)
class Occluder:
    bounds: AABB
    height: float

    def shadow_polygons(self, source_x: float, source_y: float, source_height: float) -> tuple[Polygon, ...]:
        return (projected_shadow(source_x, source_y, source_height, self),)


class ShadowCaster(Protocol):
    @property
    def bounds(self) -> AABB: ...

    def shadow_polygons(self, source_x: float, source_y: float, source_height: float) -> tuple[Polygon, ...]: ...


def projected_shadow(origin_x: float, origin_y: float, light_height: float,
                     caster: Occluder) -> tuple[Point, ...]:
    """Project the top corners of an upright caster onto the ground."""
    left, right, bottom, top = caster.bounds
    corners = ((left, bottom), (left, top), (right, bottom), (right, top))
    projected = tuple(project_point(x, y, caster.height, origin_x, origin_y, light_height)
                      for x, y in corners)
    points = sorted(set(corners + projected))
    # The footprint and projected rectangle enclose one convex shadow.
    lower = _hull_half(points)
    upper = _hull_half(reversed(points))
    return tuple(lower[:-1] + upper[:-1])


def _hull_half(points: Iterable[Point]) -> list[Point]:
    half: list[Point] = []
    for x, y in points:
        while len(half) > 1:
            ax, ay = half[-2]
            bx, by = half[-1]
            if (bx - ax) * (y - ay) - (by - ay) * (x - ax) > 0:
                break
            half.pop()
        half.append((x, y))
    return half


def rasterize_polygon(points: tuple[Point, ...], rows: list[int], width: int) -> None:
    """Mark covered pixel centers as contiguous bits on each scanline."""
    edges = []
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        if y0 > y1:
            x0, x1, y0, y1 = x1, x0, y1, y0
        if y0 < y1:
            edges.append((x0, y0, y1, (x1 - x0) / (y1 - y0)))
    if not edges:
        return
    first_row = max(0, ceil(min(edge[1] for edge in edges) - 0.5))
    last_row = min(len(rows), ceil(max(edge[2] for edge in edges) - 0.5))
    for row in range(first_row, last_row):
        y = row + 0.5
        crossings = sorted(x + (y - y0) * slope for x, y0, y1, slope in edges if y0 <= y < y1)
        for x0, x1 in zip(crossings[::2], crossings[1::2]):
            left = max(0, ceil(x0 - 0.5))
            right = min(width - 1, floor(x1 - 0.5))
            if left <= right:
                rows[row] |= ((1 << (right - left + 1)) - 1) << left


class PointLight:
    # Projection makes the lens samples coincide at ground level and spread at height.
    LENS_OFFSETS = ((-1, 0), (-0.5, -0.25), (0, 0), (0.5, -0.25), (1, 0))
    CENTER_SAMPLE = 2
    WIDTH = 44
    HEIGHT = 34

    def __init__(
        self, x: float, y: float, scale: float, color: tuple[int, int, int],
        static_casters: tuple[Occluder, ...], *, reach: float = 124, strength: float = 0.62,
        lens_radius: float = 7.5,
    ) -> None:
        self._x, self._y = x, y
        self._scale = scale
        self._height = 64 * scale
        self._range_y = reach * scale
        self._range_x = self._range_y * 0.78
        self._above = 8 * scale
        self._strength = strength
        self._color = color
        radius = lens_radius * scale
        self._origins = tuple((x + ox * radius, y + oy * radius) for ox, oy in self.LENS_OFFSETS)
        self._static = tuple(caster for caster in static_casters if self._in_range(caster))
        self._texture: pico2d.Image | None = None
        self._static_pixels = b""
        self._samples: list[tuple[int, float, int]] = []
        self._previous_casters: tuple[ShadowCaster, ...] = ()

    def _in_range(self, caster: ShadowCaster) -> bool:
        left, right, bottom, top = caster.bounds
        return (
            left < self._x + self._range_x and right > self._x - self._range_x
            and bottom < self._y + self._above and top > self._y - self._range_y
        )

    def _shadow_rows(self, casters: tuple[ShadowCaster, ...]) -> tuple[list[int], ...]:
        sx = self.WIDTH / (2 * self._range_x)
        sy = self.HEIGHT / (self._above + self._range_y)
        left, top = self._x - self._range_x, self._y + self._above
        masks = []
        for origin_x, origin_y in self._origins:
            rows = [0] * self.HEIGHT
            for caster in casters:
                for polygon in caster.shadow_polygons(origin_x, origin_y, self._height):
                    vertices = tuple(((x - left) * sx, (top - y) * sy) for x, y in polygon)
                    rasterize_polygon(vertices, rows, self.WIDTH)
            masks.append(rows)
        return tuple(masks)

    def _sample_coverage(self, casters: tuple[ShadowCaster, ...]) -> bytearray:
        covered = bytearray(self.WIDTH * self.HEIGHT)
        for sample, rows in enumerate(self._shadow_rows(casters)):
            mask = 1 << sample
            for row, bits in enumerate(rows):
                start = row * self.WIDTH
                while bits:
                    bit = bits & -bits
                    covered[start + bit.bit_length() - 1] |= mask
                    bits ^= bit
        return covered

    def _bake(self) -> None:
        width, height = self.WIDTH, self.HEIGHT
        pixels = bytearray((255, 255, 255, 0)) * (width * height)
        coverage = self._sample_coverage(self._static)
        rays = len(self._origins)
        for row in range(height):
            y = self._y + self._above - (row + 0.5) * (self._range_y + self._above) / height
            depth = (self._y - y) / self._range_y
            # A broad downward spread from a wall-mounted lens.
            for column in range(width):
                across = (2 * column + 1) / width - 1
                distance = (across / (0.82 + 0.18 * depth)) ** 2 + ((depth - 0.14) / 0.86) ** 2
                if distance >= 1:
                    continue
                fade = min(1.0, (self._y + self._above - y) / (8 * self._scale))
                opacity = 255 * self._strength * (1 - distance) ** 1.55 * fade / rays
                index = row * width + column
                covered = coverage[index]
                remaining = rays - covered.bit_count()
                if not remaining:
                    continue
                self._samples.append((index, opacity, covered))
                pixels[index * 4 + 3] = round(opacity * remaining)
        self._static_pixels = bytes(pixels)
        buffer = (ctypes.c_ubyte * len(pixels)).from_buffer(pixels)
        self._texture = make_light_texture(width, height, buffer, sdl.SDL_BLENDMODE_ADD)
        sdl.SDL_SetTextureColorMod(self._texture.texture, *self._color)

    def _refresh(self, casters: tuple[ShadowCaster, ...]) -> None:
        pixels = bytearray(self._static_pixels)
        if casters:
            coverage = self._sample_coverage(casters)
            rays = len(self._origins)
            for index, opacity, static_cover in self._samples:
                moving_cover = coverage[index]
                if moving_cover:
                    pixels[index * 4 + 3] = round(opacity * (rays - (static_cover | moving_cover).bit_count()))
        buffer = (ctypes.c_ubyte * len(pixels)).from_buffer(pixels)
        if sdl.SDL_UpdateTexture(self._texture.texture, None, buffer, self.WIDTH * 4) != 0:
            raise RuntimeError("Unable to update a point-light shadow.")
        self._previous_casters = casters

    def draw(self, camera: Camera, casters: tuple[ShadowCaster, ...], intensity: float = 1.0) -> None:
        x, y = camera.world_to_screen(self._x, self._y)
        if (
            intensity <= 0 or x + self._range_x < 0 or x - self._range_x > camera.viewport_width
            or y + self._above < 0 or y - self._range_y > camera.playfield_height
        ):
            return
        if self._texture is None:
            self._bake()
        local = tuple(caster for caster in casters if self._in_range(caster))
        if local != self._previous_casters:
            self._refresh(local)
        self._texture.opacify(intensity)
        self._texture.draw(x, y + (self._above - self._range_y) / 2,
                           self._range_x * 2, self._above + self._range_y)
