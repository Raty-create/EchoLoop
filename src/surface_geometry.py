"""Shared SDL quad drawing for raised world surfaces and sprites."""

from ctypes import c_int

import pico2d
import pico2d.pico2d as sdl


Point = tuple[float, float]
Color = tuple[int, int, int]
Region = tuple[int, int, int, int]
QUAD_INDICES = (c_int * 6)(0, 1, 2, 0, 2, 3)


def draw_surface(
    points: tuple[Point, Point, Point, Point], color: Color, alpha: int = 255,
    image: pico2d.Image | None = None, region: Region | None = None,
    *, flip_horizontal: bool = False,
) -> None:
    uv = ((0, 0),) * 4
    texture = None
    if image is not None and region is not None:
        left, bottom, width, height = region
        u0, u1 = (left + 0.5) / image.w, (left + width - 0.5) / image.w
        v0 = (image.h - bottom - height + 0.5) / image.h
        v1 = (image.h - bottom - 0.5) / image.h
        if flip_horizontal:
            u0, u1 = u1, u0
        uv = ((u0, v1), (u1, v1), (u1, v0), (u0, v0))
        texture = image.texture
    tint = sdl.SDL_Color(*color, alpha)
    vertices = (sdl.SDL_Vertex * 4)(
        *(sdl.SDL_Vertex(sdl.SDL_FPoint(x, sdl.canvas_height - y),
                         tint, sdl.SDL_FPoint(u, v)) for (x, y), (u, v) in zip(points, uv))
    )
    sdl.SDL_RenderGeometry(sdl.renderer, texture, vertices, 4, QUAD_INDICES, 6)
