"""Pixel-edged industrial stairs, projected on the same plane as the actors."""

from ctypes import byref
from math import ceil, floor

import pico2d.pico2d as sdl

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Point, draw_surface
from systems.collision import AABB, centered_bounds

STAIR_RISE = 31.0
STAIR_STEPS = 5


def stair_point(view: Camera, x: float, y: float, height: float) -> Point:
    if isinstance(view, PerspectiveView):
        return view.raised_point(x, y, height)
    return x, y + height * 0.72


def stair_opening_bounds(center: Point, outside: Point, size: float) -> AABB:
    dx, dy = outside
    half_width = size * (0.5 if dx else 0.47)
    half_height = size * (0.5 if dy else 0.47)
    return centered_bounds(*center, half_width, half_height)


def draw_stairs(view: Camera, center: Point, outside: Point, size: float, ascending: bool) -> None:
    position = view.world_to_screen(*center)
    if ascending:
        _draw_flight(view, position, outside, size, STAIR_RISE)
        return

    # The deck remains visible outside the well even when perspective shifts
    # the projected treads beyond the tile's ground footprint.
    left, right, bottom, top = stair_opening_bounds(position, outside, size)
    clip_x = ceil(left)
    clip_y = ceil(sdl.canvas_height - top)
    opening = sdl.SDL_Rect(clip_x, clip_y, floor(right) - clip_x,
                           floor(sdl.canvas_height - bottom) - clip_y)
    renderer = sdl.renderer
    previous = None
    clip = opening
    if sdl.SDL_RenderIsClipEnabled(renderer):
        previous = sdl.SDL_Rect()
        sdl.SDL_RenderGetClipRect(renderer, byref(previous))
        clip = sdl.SDL_Rect()
        if not sdl.SDL_IntersectRect(byref(previous), byref(opening), byref(clip)):
            return
    sdl.SDL_RenderSetClipRect(renderer, clip)
    try:
        _draw_flight(view, position, outside, size, -STAIR_RISE)
    finally:
        sdl.SDL_RenderSetClipRect(renderer, previous)


def _draw_flight(view: Camera, position: Point, outside: Point, size: float, rise: float) -> None:
    x, y = position
    dx, dy = outside

    def point(cross: float, along: float, height: float) -> Point:
        return stair_point(view, x - dy * cross - dx * along, y + dx * cross - dy * along, height)

    start, end = -size / 2, size / 2
    inside, side = size * 0.36, size * 0.47
    # Dark stairwell and a low metal sill mark the usable entrance.
    draw_surface((point(-side, start, 0), point(side, start, 0),
                  point(side, end, 0), point(-side, end, 0)), (24, 31, 43))
    draw_surface((point(-side, start, 0), point(side, start, 0),
                  point(side, start + 3, 0), point(-side, start + 3, 0)), (193, 149, 85))
    spacing = size / STAIR_STEPS
    steps = range(STAIR_STEPS - 1, -1, -1) if dy < 0 else range(STAIR_STEPS)
    for step in steps:
        near = start + step * spacing
        far = near + spacing
        height = rise * (step + 0.5) / STAIR_STEPS
        previous = rise * step / STAIR_STEPS
        draw_surface((point(-inside, near, previous), point(inside, near, previous),
                      point(inside, near, height), point(-inside, near, height)), (57, 70, 82))
        top = (153 - 9 * step, 163 - 8 * step, 170 - 7 * step)
        draw_surface((point(-inside, near, height), point(inside, near, height),
                      point(inside, far, height), point(-inside, far, height)), top)
        draw_surface((point(-inside, near, height), point(inside, near, height),
                      point(inside, near + 1.5, height), point(-inside, near + 1.5, height)),
                     (192 - 10 * step, 198 - 9 * step, 201 - 9 * step))

    # Individual riser edges stay visible along the side of each flight.
    for offset in (-side, side):
        for step in steps:
            near = start + step * spacing
            far = near + spacing
            height = rise * (step + 0.5) / STAIR_STEPS
            underside = max(0, height - 4) if rise > 0 else height - 4
            draw_surface((point(offset, near, underside), point(offset, far, underside),
                          point(offset, far, height), point(offset, near, height)), (108, 122, 132))
