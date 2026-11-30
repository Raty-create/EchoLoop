"""Draw a pressure plate keyed to an echo's presence."""

from camera import Camera
from surface_geometry import draw_surface
from systems.collision import AABB


def draw_echo_plate(camera: Camera, bounds: AABB, elevation: float, pressed: bool) -> None:
    left, right, bottom, top = bounds
    left, bottom = camera.world_to_screen(left, bottom)
    right, top = camera.world_to_screen(right, top)
    point = camera.raised_point
    height = elevation + (0.6 if pressed else 3.0)
    corners = (point(left, bottom, height), point(right, bottom, height),
               point(right, top, height), point(left, top, height))
    draw_surface((point(left, bottom, elevation), point(right, bottom, elevation), corners[1], corners[0]),
                 (28, 55, 69))
    draw_surface(corners, (155, 238, 217) if pressed else (88, 157, 174))
    inset = 2
    draw_surface((point(left + inset, bottom + inset, height), point(right - inset, bottom + inset, height),
                  point(right - inset, top - inset, height), point(left + inset, top - inset, height)),
                 (47, 109, 110) if pressed else (30, 62, 78))
    x, y = (left + right) / 2, (bottom + top) / 2
    draw_surface((point(x - 8, y, height), point(x, y - 7, height),
                  point(x + 8, y, height), point(x, y + 7, height)),
                 (204, 255, 224) if pressed else (95, 182, 191))
