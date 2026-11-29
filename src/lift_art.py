"""Draw the freight shaft across the exposed faces of two storeys."""

from __future__ import annotations

from collections.abc import Callable

from camera import Camera
from perspective import PerspectiveView
from surface_geometry import Color, Point, draw_surface


class ShaftFaces:
    """Project horizontal depth and vertical travel on separate axes."""

    def __init__(self, x: float, y: float, *, axis: float = 0.0,
                 view: PerspectiveView | None = None) -> None:
        self.x, self.y = x, y
        self.axis = axis
        self.view = view

    def point(self, x: float, depth: float, height: float) -> Point:
        px = self.x + x + depth * 0.24 + height * self.axis
        py = self.y + height + depth * 0.68
        if self.view is not None:
            return self.view.plane_from_screen(px, py)
        return px, py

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


def draw_storey_wall(view: Camera, x: float, lower_edge: float, upper_edge: float,
                     enclosure: float) -> None:
    """Show the same exterior wall continuing behind the exposed elevator."""
    sx, base = view.world_to_screen(x, lower_edge)
    _, top = view.world_to_screen(x, upper_edge)
    art = ShaftFaces(sx, base)
    gap = top - base
    if enclosure > 0:
        # The enclosing walls gradually take over as the cabin clears the landing.
        alpha = round(255 * enclosure)
        perspective = view if isinstance(view, PerspectiveView) else None
        px, py = perspective.project_plane(sx, base) if perspective is not None else (sx, base)
        shaft = ShaftFaces(px, py, view=perspective)
        for index in range(-6, 7):
            left = index * 57 - 28
            shade = max(0, 6 - abs(index))
            point = shaft.point
            for start, end, color in (
                (left, left + 57, (14 + 3 * shade, 19 + 3 * shade, 28 + 4 * shade)),
                (left + 2, left + 5, (20 + 3 * shade, 25 + 3 * shade, 37 + 4 * shade)),
            ):
                draw_surface((point(start, 0, -210), point(end, 0, -210),
                              point(end, 0, 455), point(start, 0, 455)), color, alpha)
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
    view: Camera, bottom: Point, top: Point, deck_y: float, pose: float, powered: bool,
    room_floor: int | None,
    draw_rider: Callable[[], None] | None = None,
) -> None:
    base = view.world_to_screen(*bottom)
    summit = view.world_to_screen(*top)
    deck = view.world_to_screen(bottom[0], deck_y)
    perspective = view if isinstance(view, PerspectiveView) else None
    if perspective is not None:
        base = perspective.project_plane(*base)
        summit = perspective.project_plane(*summit)
        deck = perspective.project_plane(*deck)
    x, low = base
    top_x, high = summit
    height = high - low
    if height <= 0:
        return
    # Project the hoist separately from the tiled rooms. Its landing centers still
    # register with the room and the character under the perspective camera.
    art = ShaftFaces(x, low, axis=(top_x - x) / height, view=perspective)
    cyan, amber = (132, 222, 219), (241, 183, 101)

    # The back wall recedes behind the platform. The side piers bear the upper slab.
    art.upright(-99, 99, 28, -29, height + 76, (28, 33, 46))
    art.upright(-35, 35, 26, -26, height + 74, (12, 17, 26))
    for left, right in ((-98, -33), (33, 98)):
        art.block(left, right, 3, 28, -19, height, (79, 83, 97),
                  (45, 49, 63), (34, 40, 53))
        for z in range(30, round(height), 50):
            art.upright(left + 8, right - 7, 2, z, z + 2, (64, 68, 81))
    for rail in (-25, 24):
        art.block(rail, rail + 4, 12, 17, -12, height + 66,
                  (156, 167, 177), (84, 97, 113), (56, 68, 82))

    # Floor plates and their exposed thickness give fixed references during the ride.
    for floor, z, accent in ((0, 0.0, cyan), (1, height, amber)):
        # A closed landing door reads as a wall between the shaft and the floor.
        # The two doors only open at their own stop.
        opening = max(0.0, 1 - abs(pose - floor) / 0.15) if room_floor == floor else 0.0
        art.upright(-30, 30, 20, z + 46, z + 63, (64, 73, 86))
        for jamb in (-32, 27):
            art.upright(jamb, jamb + 5, 18, z, z + 52, (94, 106, 120))
        leaf = 24 * (1 - opening)
        if leaf > 0:
            for left, right in ((-24, -24 + leaf), (24 - leaf, 24)):
                art.upright(left, right, 19, z + 1, z + 46, (55, 64, 79))
                art.upright(left, right, 18.7, z + 30, z + 33, (83, 94, 109))
        art.upright(-12, 12, 18, z + 51, z + 55, accent)
        for left, right in ((-102, -22), (22, 102)):
            art.block(left, right, -28, 20, z - 23, z, (84, 92, 107),
                      (51, 57, 71), (39, 44, 58))
            art.upright(left, right, -28.2, z - 4, z - 2, accent)
        art.floor_number(floor, z, accent)
        light = accent if pose == floor else (92, 78, 76)
        art.upright(-37, -30, -29, z - 14, z - 7, light)

    # A cable, deep platform and cage uprights move as one assembly.
    z = max(0.0, min(height, deck[1] - low))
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
