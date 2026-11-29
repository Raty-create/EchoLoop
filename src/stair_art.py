"""Pixel-edged industrial stairs, projected on the same plane as the actors."""

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Point, draw_surface

STAIR_RISE = 31.0
STAIR_STEPS = 5


def stair_point(view: Camera, x: float, y: float, height: float) -> Point:
    if isinstance(view, PerspectiveView):
        return view.raised_point(x, y, height)
    return x, y + height * 0.72


def draw_stairs(view: Camera, center: Point, outside: Point, size: float, ascending: bool) -> None:
    x, y = view.world_to_screen(*center)
    dx, dy = outside
    rise = STAIR_RISE if ascending else -STAIR_RISE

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
            draw_surface((point(offset, near, height - 4), point(offset, far, height - 4),
                          point(offset, far, height), point(offset, near, height)), (108, 122, 132))
