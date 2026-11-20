"""Shared SDL quad drawing for raised world surfaces and sprites."""

from ctypes import c_float, c_int, sizeof
from functools import lru_cache

import pico2d
import pico2d.pico2d as sdl


Point = tuple[float, float]
Color = tuple[int, int, int]
Region = tuple[int, int, int, int]
QUAD_INDICES = (c_int * 6)(0, 1, 2, 0, 2, 3)
QuadCoordinates = c_float * 8
EMPTY_UV = QuadCoordinates()


@lru_cache(maxsize=2048)
def _texture_coordinates(image_width: int, image_height: int, region: Region, flip: bool):
    left, bottom, width, height = region
    u0, u1 = (left + 0.5) / image_width, (left + width - 0.5) / image_width
    v0 = (image_height - bottom - height + 0.5) / image_height
    v1 = (image_height - bottom - 0.5) / image_height
    if flip:
        u0, u1 = u1, u0
    return QuadCoordinates(u0, v1, u1, v1, u1, v0, u0, v0)


def draw_surface(
    points: tuple[Point, Point, Point, Point], color: Color, alpha: int = 255,
    image: pico2d.Image | None = None, region: Region | None = None,
    *, flip_horizontal: bool = False,
) -> None:
    uv = EMPTY_UV
    texture = None
    if image is not None and region is not None:
        uv = _texture_coordinates(image.w, image.h, region, flip_horizontal)
        texture = image.texture
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = points
    height = sdl.canvas_height
    positions = QuadCoordinates(ax, height - ay, bx, height - by, cx, height - cy, dx, height - dy)
    tint = sdl.SDL_Color(*color, alpha)
    # Every corner shares a tint. SDL reads it with a zero-byte stride.
    sdl.SDL_RenderGeometryRaw(
        sdl.renderer, texture, positions, 2 * sizeof(c_float), tint, 0,
        uv, 2 * sizeof(c_float), 4, QUAD_INDICES, 6, sizeof(c_int),
    )
