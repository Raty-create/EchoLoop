"""Draw the freight deck and the backdrop visible between floors."""

import pico2d.pico2d as sdl

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Point, draw_surface


def draw_lift_background(
    view: Camera, x: float, lower_edge: float, upper_edge: float, visibility: float,
) -> None:
    """Restore the recessed wall panels behind the moving deck."""
    alpha = round(visibility * 255)
    if alpha <= 0:
        return
    sx, base = view.world_to_screen(x, lower_edge)
    _, top = view.world_to_screen(x, upper_edge)
    sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        if isinstance(view, PerspectiveView):
            px, py = view.project_plane(sx, base)
            from_screen = view.plane_from_screen
        else:
            px, py = sx, base

            def from_screen(x: float, y: float) -> Point:
                return x, y

        for index in range(-6, 7):
            left = px + index * 57 - 28
            shade = 6 - abs(index)
            for start, end, color in (
                (left, left + 57, (14 + 3 * shade, 19 + 3 * shade, 28 + 4 * shade)),
                (left + 2, left + 5, (20 + 3 * shade, 25 + 3 * shade, 37 + 4 * shade)),
            ):
                draw_surface((from_screen(start, py - 210), from_screen(end, py - 210),
                              from_screen(end, py + 455), from_screen(start, py + 455)), color, alpha)

        for index in range(-5, 6):
            left = sx + index * 53 - 26
            tint = max(0, 5 - abs(index))
            draw_surface(((left, base), (left + 53, base), (left + 53, top), (left, top)),
                         (13 + 4 * tint, 18 + 4 * tint, 27 + 5 * tint), alpha)
            draw_surface(((left + 3, top - 8), (left + 50, top - 8),
                          (left + 50, top - 5), (left + 3, top - 5)),
                         (18 + 5 * tint, 23 + 5 * tint, 33 + 6 * tint), alpha)
    finally:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)


def draw_lift_platform(view: Camera, center: Point, size: float, *, alpha: int) -> None:
    x, y = view.world_to_screen(*center)
    half = size / 2
    left, right, front, back = x - half, x + half, y - half, y + half
    depth = size * 0.14

    def underside(px: float, py: float) -> Point:
        if isinstance(view, PerspectiveView):
            return view.raised_point(px, py, -depth)
        return px, py - depth

    if alpha < 255:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        draw_surface((underside(left, front), underside(right, front),
                      (right, front), (left, front)), (49, 63, 74), alpha)
        draw_surface((underside(right, front), underside(right, back),
                      (right, back), (right, front)), (67, 81, 92), alpha)
        draw_surface(((left, front), (right, front), (right, back), (left, back)),
                     (112, 130, 142), alpha)

        # Traction ribs and the edge stripe sit inside the boardable surface.
        for step in (-0.22, 0.0, 0.22):
            rib = y + step * size
            draw_surface(((left + size * 0.18, rib), (right - size * 0.18, rib),
                          (right - size * 0.18, rib + 1), (left + size * 0.18, rib + 1)),
                         (82, 100, 111), alpha)
        draw_surface(((left + 2, front + 2), (right - 2, front + 2),
                      (right - 2, front + 4), (left + 2, front + 4)), (224, 170, 87), alpha)
    finally:
        if alpha < 255:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)
