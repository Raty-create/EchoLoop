"""Draw a rising water surface and the platforms above it."""

from math import ceil, floor, sin

import pico2d.pico2d as sdl

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Point, draw_surface
from systems.collision import AABB


def draw_flood_water(view: Camera, bounds: AABB, height: float, level: float, elapsed: float) -> None:
    if level <= 0:
        return
    left, right, front, back = bounds
    x0, y0 = view.world_to_screen(left, front)
    x1, y1 = view.world_to_screen(right, back)

    def surface(x: float, y: float) -> Point:
        return view.raised_point(x, y, height)

    alpha = round(205 * min(1.0, level * 1.3))
    # Fill from the ground line to the raised surface at the flooded floor's front edge.
    sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        draw_surface(((x0, y0), (x1, y0), surface(x1, y0), surface(x0, y0)), (23, 73, 94), alpha)
        draw_surface((surface(x0, y0), surface(x1, y0), surface(x1, y1), surface(x0, y1)),
                     (24, 85, 105), alpha)
        # Use world-space ripple positions so the surface is stable while the camera pans.
        first_row = floor(max(front, view.y - 60) / 22)
        last_row = ceil(min(back, view.y + view.playfield_height + 32) / 22)
        first_col = floor(max(left, view.x - 70) / 83)
        last_col = ceil(min(right, view.x + view.viewport_width + 50) / 83)
        for row in range(first_row, last_row):
            for column in range(first_col, last_col):
                phase = (column * 17 + row * 11) % 29
                wave = elapsed * 1.6 + phase * 0.63
                x = column * 83 + 18 * sin(wave * 0.72) + phase
                y = row * 22 + 5 * sin(wave) + phase % 13
                start, end = max(left, x), min(right, x + 20 + phase % 23)
                if front <= y < back - 1.5 and start < end:
                    sx, sy = view.world_to_screen(start, y)
                    ex, _ = view.world_to_screen(end, y)
                    peak = sx + (ex - sx) * 0.58
                    draw_surface((surface(sx, sy), surface(peak, sy + 1.8), surface(ex, sy + 0.5),
                                  surface(peak, sy + 0.3)), (124, 210, 209),
                                 round(alpha * (0.23 + 0.13 * sin(wave))))
    finally:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)


def draw_flood_deck(view: Camera, bounds: AABB, height: float, waterline: float, *,
                    floating: bool = False) -> None:
    left, right, front, back = bounds
    x0, y0 = view.world_to_screen(left, front)
    x1, y1 = view.world_to_screen(right, back)
    point = view.raised_point
    foot = max(0.0, waterline - 3) if floating else 0.0
    face = (103, 78, 56) if floating else (56, 71, 74)
    top = (157, 133, 85) if floating else (108, 128, 118)
    trim = (245, 200, 108) if floating else (171, 189, 145)

    def top_rect(x: float, y: float, right: float, back: float, color: tuple[int, int, int]) -> None:
        draw_surface((point(x, y, height), point(right, y, height), point(right, back, height),
                      point(x, back, height)), color)

    draw_surface((point(x0, y0, foot), point(x1, y0, foot), point(x1, y0, height),
                  point(x0, y0, height)), face)
    if waterline > foot:
        draw_surface((point(x0, y0, foot), point(x1, y0, foot), point(x1, y0, waterline),
                      point(x0, y0, waterline)), (37, 87, 102))
    if isinstance(view, PerspectiveView):
        eye = view.eye_on_plane[0]
        if eye < x0 or eye > x1:
            x = x0 if eye < x0 else x1
            draw_surface((point(x, y0, foot), point(x, y1, foot), point(x, y1, height),
                          point(x, y0, height)), face)
    top_rect(x0, y0, x1, y1, top)
    top_rect(x0 + 1, y0 + 2, x1 - 1, y0 + 4, trim)
    top_rect(x0 + 1, y1 - 4, x1 - 1, y1 - 2, trim)
    length, depth = x1 - x0, y1 - y0
    if length >= depth:
        for x in range(10, int(length) - 2, 10):
            top_rect(x0 + x, y0 + 5, x0 + x + 1, y1 - 5, face)
    else:
        for y in range(10, int(depth) - 2, 10):
            top_rect(x0 + 3, y0 + y, x1 - 3, y0 + y + 1, face)
