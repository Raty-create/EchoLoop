"""Draw the moving freight deck within its boardable footprint."""

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Point, draw_surface


def draw_lift_platform(view: Camera, center: Point, size: float) -> None:
    x, y = view.world_to_screen(*center)
    half = size / 2
    left, right, front, back = x - half, x + half, y - half, y + half
    depth = size * 0.14

    def underside(px: float, py: float) -> Point:
        if isinstance(view, PerspectiveView):
            return view.raised_point(px, py, -depth)
        return px, py - depth

    draw_surface((underside(left, front), underside(right, front),
                  (right, front), (left, front)), (49, 63, 74))
    draw_surface((underside(right, front), underside(right, back),
                  (right, back), (right, front)), (67, 81, 92))
    draw_surface(((left, front), (right, front), (right, back), (left, back)),
                 (112, 130, 142))

    # Traction ribs and the edge stripe sit inside the boardable surface.
    for step in (-0.22, 0.0, 0.22):
        rib = y + step * size
        draw_surface(((left + size * 0.18, rib), (right - size * 0.18, rib),
                      (right - size * 0.18, rib + 1), (left + size * 0.18, rib + 1)),
                     (82, 100, 111))
    draw_surface(((left + 2, front + 2), (right - 2, front + 2),
                  (right - 2, front + 4), (left + 2, front + 4)), (224, 170, 87))
