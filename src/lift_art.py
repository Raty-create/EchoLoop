"""Draw the freight shaft across the exposed faces of two storeys."""

from __future__ import annotations

from collections.abc import Callable

from camera import Camera
from surface_geometry import Color, Point, draw_surface


class ShaftFaces:
    """Project horizontal depth and vertical travel on separate axes."""

    def __init__(self, x: float, y: float) -> None:
        self.x, self.y = x, y

    def point(self, x: float, depth: float, height: float) -> Point:
        return self.x + x + depth * 0.24, self.y + height + depth * 0.68

    def upright(self, left: float, right: float, depth: float, bottom: float, top: float,
                color: Color) -> None:
        point = self.point
        draw_surface((point(left, depth, bottom), point(right, depth, bottom),
                      point(right, depth, top), point(left, depth, top)), color)

    def block(self, left: float, right: float, front: float, back: float,
              bottom: float, top: float, surface: Color, face: Color, side: Color) -> None:
        point = self.point
        lf, rf, rb, lb = (point(left, front, top), point(right, front, top),
                          point(right, back, top), point(left, back, top))
        draw_surface((point(right, front, bottom), point(right, back, bottom), rb, rf), side)
        self.upright(left, right, front, bottom, top, face)
        draw_surface((lf, rf, rb, lb), surface)

    def floor_number(self, floor: int, height: float, color: Color) -> None:
        # Pixel lettering cast into the fascia beside each landing.
        numbers = (
            ("010", "110", "010", "010", "111"),
            ("111", "001", "111", "100", "111"),
        )
        letter = ("111", "100", "110", "100", "100")
        self.upright(39, 66, -28.8, height - 20, height - 3, (31, 36, 47))
        for index, glyph in enumerate((numbers[floor], letter)):
            for row, cells in enumerate(glyph):
                for column, cell in enumerate(cells):
                    if cell == "1":
                        x = 42 + index * 12 + column * 2.6
                        self.upright(x, x + 2.6, -29, height - 7.6 - row * 2.6,
                                     height - 5 - row * 2.6, color)


def draw_storey_wall(view: Camera, x: float, lower_edge: float, upper_edge: float) -> None:
    """Show the same exterior wall continuing behind the exposed elevator."""
    sx, base = view.world_to_screen(x, lower_edge)
    _, top = view.world_to_screen(x, upper_edge)
    art = ShaftFaces(sx, base)
    gap = top - base
    # Recessed wall bays shade out at the edge of the exposed rooms.
    for index in range(-5, 6):
        left = index * 53 - 26
        tint = max(0, 5 - abs(index))
        art.upright(left, left + 53, 0, 0, gap, (13 + 4 * tint, 18 + 4 * tint, 27 + 5 * tint))
        art.upright(left + 3, left + 50, 0, gap - 8, gap - 5,
                    (18 + 5 * tint, 23 + 5 * tint, 33 + 6 * tint))
        if tint:
            art.upright(left, left + 3, 0, 3, gap - 3,
                        (18 + 4 * tint, 21 + 4 * tint, 33 + 5 * tint))
    for x_offset in (-144, 142):
        art.block(x_offset, x_offset + 12, -1, 10, 0, gap, (63, 66, 73),
                  (44, 47, 56), (33, 36, 46))


def draw_lift(
    view: Camera, bottom: Point, top: Point, deck_height: float, pose: float, powered: bool,
    draw_rider: Callable[[], None] | None = None,
) -> None:
    x, low = view.world_to_screen(*bottom)
    _, high = view.world_to_screen(*top)
    height = high - low
    art = ShaftFaces(x, low)
    cyan, amber = (132, 222, 219), (241, 183, 101)

    # The back wall recedes behind the platform. The side piers bear the upper slab.
    art.upright(-85, 85, 28, -19, height + 68, (28, 33, 46))
    art.upright(-30, 30, 26, -16, height + 66, (15, 21, 31))
    for left, right in ((-85, -30), (30, 85)):
        art.block(left, right, 3, 28, -19, height, (79, 83, 97),
                  (45, 49, 63), (34, 40, 53))
        for z in range(30, round(height), 50):
            art.upright(left + 8, right - 7, 2, z, z + 2, (64, 68, 81))
    for rail in (-25, 24):
        art.block(rail, rail + 4, 12, 17, -12, height + 66,
                  (156, 167, 177), (84, 97, 113), (56, 68, 82))

    # Floor plates and their exposed thickness give fixed references during the ride.
    for floor, z, accent in ((0, 0.0, cyan), (1, height, amber)):
        for left, right in ((-102, -22), (22, 102)):
            art.block(left, right, -28, 20, z - 23, z, (84, 92, 107),
                      (51, 57, 71), (39, 44, 58))
            art.upright(left, right, -28.2, z - 4, z - 2, accent)
        art.floor_number(floor, z, accent)
        light = accent if pose == floor else (92, 78, 76)
        art.upright(-37, -30, -29, z - 14, z - 7, light)

    # A cable, deep platform and cage uprights move as one assembly.
    z = max(0.0, min(height, deck_height))
    art.upright(-2, 2, 17, z + 62, height + 68, (146, 157, 165))
    for edge in (-21, 18):
        art.block(edge, edge + 3, 19, 24, z, z + 56, (149, 165, 174),
                  (74, 91, 108), (51, 66, 81))
    art.block(-22, 22, 13, 26, z + 53, z + 60, (113, 128, 145),
              (73, 87, 105), (48, 60, 75))
    art.block(-21, 21, -28, 27, z - 12, z, (116, 133, 145),
              (51, 65, 80), (69, 86, 99))
    for stripe in range(-16, 19, 7):
        art.upright(stripe, stripe + 4, -28.2, z - 7, z - 4, amber)
    art.upright(-4, 4, -28.3, z - 10, z - 8, cyan if powered else (141, 101, 82))

    if draw_rider is not None:
        draw_rider()

    for edge in (-21, 18):
        art.block(edge, edge + 3, -28, -24, z, z + 21, (150, 167, 180),
                  (59, 73, 91), (87, 101, 118))
    if 0 < pose < 1:
        art.upright(-20, 20, -28.5, z + 14, z + 17, (147, 167, 177))
