"""Raised laboratory surfaces, equipment, and wall fading."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, pi, sin
from typing import TYPE_CHECKING

from perspective import PerspectiveView
from surface_geometry import Color, Point, draw_surface
from systems.collision import AABB

if TYPE_CHECKING:
    from camera import Camera
    from entities.player import Player
    from stages.tile_map import TileMap


Quad = tuple[Point, Point, Point, Point]


@dataclass(frozen=True)
class PartitionFaces:
    top: Quad
    front: Quad | None
    side: Quad | None


def partition_faces(
    x: float, y: float, size: int, edges: tuple[bool, bool, bool],
    view: PerspectiveView | None = None,
) -> PartitionFaces:
    half = size / 2
    left, right, bottom, top = x - half, x + half, y - half, y + half
    shift = round(size * LabDepthRoom.TOP_SHIFT)
    rise = round(size * LabDepthRoom.HEIGHT)

    def cap(px: float, py: float) -> Point:
        if view is not None:
            return view.raised_point(px, py, rise * LabDepthRoom.Z_SCALE)
        return px + shift, py + rise

    fl, fr = cap(left, bottom), cap(right, bottom)
    bl, br = cap(left, top), cap(right, top)
    front, west, east = edges
    eye_x = view.viewport_width / 2 if view is not None else left
    side = None
    if west and eye_x <= left:
        side = ((left, top), (left, bottom), fl, bl)
    elif east and eye_x >= right:
        side = ((right, bottom), (right, top), br, fr)
    face = ((left, bottom), (right, bottom), fr, fl) if front else None
    return PartitionFaces((fl, fr, br, bl), face, side)


def _overlap_area(face: Quad, bounds: AABB) -> float:
    """Clip a visible face to the character's on-screen body."""
    left, right, bottom, top = bounds
    polygon = list(face)
    for axis, edge, sign in ((0, left, 1), (0, right, -1), (1, bottom, 1), (1, top, -1)):
        if not polygon:
            return 0.0
        clipped = []
        previous = polygon[-1]
        previous_distance = (previous[axis] - edge) * sign
        for point in polygon:
            distance = (point[axis] - edge) * sign
            if (distance >= 0) != (previous_distance >= 0):
                ratio = previous_distance / (previous_distance - distance)
                clipped.append((previous[0] + (point[0] - previous[0]) * ratio,
                                previous[1] + (point[1] - previous[1]) * ratio))
            if distance >= 0:
                clipped.append(point)
            previous, previous_distance = point, distance
        polygon = clipped
    return abs(sum(ax * by - ay * bx
                   for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]))) / 2


class LabDepthRoom:
    """Fade the raised wall tiles that overlap the player from the front."""

    WORKBENCH = (10, 6)
    HEIGHT = 0.76
    TOP_SHIFT = 0.16
    Z_SCALE = 2.0
    MIN_OPACITY = 0.23
    FADE_PER_SECOND = 4.8
    FADE_START_COVERAGE = 0.12
    FULL_FADE_COVERAGE = 0.48

    def __init__(self, tile_map: TileMap) -> None:
        self._size = tile_map.tile_size
        self._height = tile_map.height
        self._entry_lab = tile_map.zone_style == 0
        self._wall_positions = {
            tile: (*tile_map.position_for_tile(tile), tile_map.wall_edges(*tile))
            for tile in tile_map._find_tiles(tile_map.WALL)
        }
        self.wall_opacity = dict.fromkeys(self._wall_positions, 1.0)
        self._fading: set[tuple[int, int]] = set()
        self._player: Player | None = None
        self._elapsed = 0.0

    def opacity_at(self, column: int, row: int, whole_stage: bool) -> float | None:
        if whole_stage or (self._entry_lab and 7 <= column <= 13 and 4 <= row <= 8):
            return self.wall_opacity.get((column, row))
        return None

    def has_workbench(self, column: int, row: int) -> bool:
        return self._entry_lab and (column, row) == self.WORKBENCH

    def observe(self, player: Player, delta_time: float) -> None:
        self._player = player
        self._elapsed += delta_time

    def prepare(self, camera: Camera | None) -> None:
        player = self._player
        if player is None or self._elapsed <= 0:
            return
        perspective = camera if isinstance(camera, PerspectiveView) else None
        foot_y = player.y + player.SPRITE_FOOT_OFFSET
        gx, gy = camera.world_to_screen(player.x, foot_y) if camera else (player.x, foot_y)
        foot_x_on_plane, foot_y_on_plane = round(gx), round(gy)
        scale = perspective.scale_on_plane(foot_y_on_plane) if perspective is not None else 1.0
        x, y = (perspective.project_plane(foot_x_on_plane, foot_y_on_plane)
                if perspective is not None else (foot_x_on_plane, foot_y_on_plane))
        size = player.RENDER_SIZE * scale
        # Ignore hands, effects and transparent sprite padding around the main body.
        body = (x - size * 0.25, x + size * 0.25, y + size * 0.08, y + size * 0.91)
        body_area = (body[1] - body[0]) * (body[3] - body[2])
        step = self._elapsed * self.FADE_PER_SECOND
        self._elapsed = 0.0
        column = int(player.x // self._size)
        row = self._height - 1 - int(foot_y // self._size)
        nearby = {
            (c, r) for c in range(column - 5, column + 6) for r in range(row - 1, row + 4)
            if (c, r) in self._wall_positions
        }
        for tile in nearby | self._fading:
            wall_x, wall_y, edges = self._wall_positions[tile]
            current = self.wall_opacity[tile]
            coverage = 0.0
            if (tile in nearby and self.opacity_at(*tile, perspective is not None) is not None
                    and abs(wall_x - player.x) < 5 * self._size
                    and wall_y - self._size / 2 < foot_y < wall_y + 3 * self._size):
                px, py = camera.world_to_screen(wall_x, wall_y) if camera else (wall_x, wall_y)
                faces = partition_faces(px, py, self._size, edges, perspective)
                for face in (faces.top, faces.front, faces.side):
                    if face is not None:
                        polygon = (tuple(perspective.project_plane(*point) for point in face)
                                   if perspective is not None else face)
                        coverage += _overlap_area(polygon, body) / body_area
            fraction = (coverage - self.FADE_START_COVERAGE) / (
                self.FULL_FADE_COVERAGE - self.FADE_START_COVERAGE
            )
            target = 1.0 - (1.0 - self.MIN_OPACITY) * max(0.0, min(1.0, fraction))
            opacity = current + max(-step, min(step, target - current))
            self.wall_opacity[tile] = opacity
            if opacity < 1.0:
                self._fading.add(tile)
            else:
                self._fading.discard(tile)


class LabModel:
    def __init__(self, x: float, y: float, scale: float, view: PerspectiveView | None) -> None:
        self.x, self.y, self.scale, self.view = x, y, scale, view
        self._eye_x = (view.eye_on_plane[0] - x) / scale if view is not None else float("-inf")

    def point(self, dx: float, dy: float, height: float) -> Point:
        scale = self.scale
        if self.view is not None:
            return self.view.raised_point(self.x + dx * scale, self.y + dy * scale,
                                          height * scale * LabDepthRoom.Z_SCALE)
        return self.x + (dx + height * 0.21) * scale, self.y + (dy + height) * scale

    def block(
        self,
        left: float, front: float, right: float, back: float, bottom: float, top: float,
        surface: Color, face: Color, side: Color,
    ) -> None:
        point = self.point
        lf, rf = point(left, front, bottom), point(right, front, bottom)
        lb = point(left, back, bottom)
        lt, rt = point(left, front, top), point(right, front, top)
        lbt, rbt = point(left, back, top), point(right, back, top)
        if self._eye_x >= right:
            draw_surface((rf, point(right, back, bottom), rbt, rt), side)
        elif self._eye_x <= left:
            draw_surface((lb, lf, lt, lbt), side)
        draw_surface((lf, rf, rt, lt), face)
        draw_surface((lt, rt, rbt, lbt), surface)

    def farthest_first(self, centers: tuple[float, ...]) -> list[float]:
        return sorted(centers, key=lambda center: abs(center - self._eye_x), reverse=True)

    def front_face(
        self, left: float, right: float, low: float, high: float, front: float,
    ) -> Quad:
        point = self.point
        return (point(left, front, low), point(right, front, low),
                point(right, front, high), point(left, front, high))

    def panel(
        self,
        left: float, right: float, low: float, high: float, front: float, color: Color,
    ) -> None:
        draw_surface(self.front_face(left, right, low, high, front), color)

    def octagonal_column(
        self, radius_x: float, radius_y: float, bottom: float, top: float,
        wall: Color, lid: Color,
    ) -> None:
        eye_x, eye_y = self.view.eye_on_plane
        eye_x, eye_y = (eye_x - self.x) / self.scale, (eye_y - self.y) / self.scale
        rim = tuple((radius_x * cos(pi / 8 + i * pi / 4),
                     radius_y * sin(pi / 8 + i * pi / 4)) for i in range(8))
        upper = tuple(self.point(x, y, top) for x, y in rim)
        for index, (x, y) in enumerate(rim):
            next_index = (index + 1) % len(rim)
            nx, ny = rim[next_index]
            dx, dy = nx - x, ny - y
            if dx * (eye_y - y) - dy * (eye_x - x) >= 0:
                continue
            light = 0.78 + 0.19 * cos(index * pi / 4)
            shadow = tuple(round(channel * light) for channel in wall)
            draw_surface((self.point(x, y, bottom), self.point(nx, ny, bottom),
                          upper[next_index], upper[index]), shadow)
        for i in (1, 3, 5):
            draw_surface((upper[0], upper[i], upper[i + 1], upper[i + 2]), lid)


def draw_workbench(x: float, y: float, scale: float, view: PerspectiveView | None = None) -> None:
    """Build a steel lab bench with raised cabinetry and a terminal."""
    model = LabModel(x, y, scale, view)
    block, panel = model.block, model.panel
    block(-17, -17, 17, 13, 0, 3, (52, 63, 64), (30, 41, 46), (38, 51, 53))
    block(-16, -15, 16, 12, 3, 22, (115, 132, 130), (65, 82, 86), (85, 102, 102))
    panel(-12, 1, 6, 18, -15, (80, 99, 102))
    panel(4, 13, 6, 18, -15, (50, 67, 71))
    panel(-8, -3, 14, 16, -15, (174, 187, 180))
    panel(6, 11, 14, 16, -15, (157, 174, 168))
    block(-19, -17, 19, 14, 22, 26, (134, 155, 153), (116, 136, 135), (137, 155, 149))
    panel(-18, 18, 25, 26, -17, (183, 200, 188))
    block(-12, 2, 4, 10, 26, 40, (91, 112, 108), (46, 61, 63), (69, 88, 86))
    panel(-10, 2, 29, 38, 2, (30, 52, 53))
    panel(-8, -2, 34, 36, 2, (124, 218, 183))
    panel(-8, 0, 31, 32, 2, (79, 131, 125))
    block(-11, -9, 3, -2, 26, 27, (100, 117, 110), (70, 89, 87), (85, 102, 97))
    block(8, -6, 15, 5, 26, 28, (114, 146, 134), (72, 102, 96), (92, 126, 117))
    block(9, -5, 14, 0, 28, 33, (196, 221, 202), (114, 174, 160), (137, 194, 170))


def draw_facility_prop(
    x: float, y: float, scale: float, equipment: bool, elapsed: float, phase: float,
    view: PerspectiveView, accent: Color,
) -> None:
    """Build power units and service carts with distinct footprints and heights."""
    model = LabModel(x, y, scale, view)
    block, panel = model.block, model.panel
    block(-17, -16, 17, 13, 0, 4, (75, 84, 81), (36, 46, 47), (53, 64, 65))
    if equipment:
        block(-17, -15, 17, 13, 4, 22, (145, 158, 150), (84, 101, 103), (102, 119, 117))
        block(-17, -15, 17, 13, 22, 26, accent, (144, 147, 127), (157, 167, 151))
        block(-14, -10, 4, 9, 26, 37, (132, 153, 145), (60, 84, 84), (86, 112, 108))
        panel(-11, 1, 28, 34, -10, (29, 45, 49))
        lamp = (123, 211, 174) if (elapsed * 1.6 + phase) % 1 < 0.72 else (61, 106, 96)
        panel(-8, -3, 30, 32, -10, lamp)
        panel(-14, 14, 5, 7, -15, (50, 65, 66))
        panel(-13, -3, 11, 14, -15, (204, 155, 80) if phase < 0.5 else (161, 179, 160))
        for low in (10, 13, 16):
            panel(3, 13, low, low + 1, -15, (53, 67, 72))
        for center in model.farthest_first((9, 13)):
            block(center - 1, -8, center + 1, 9, 26, 28,
                  (122, 134, 123), (70, 91, 91), (97, 114, 106))
    else:
        block(-15, -14, 15, 12, 4, 17, (142, 133, 108), (91, 84, 73), (113, 105, 89))
        block(-17, -15, 17, 13, 17, 20, (163, 154, 127), (129, 118, 93), (142, 132, 110))
        panel(-12, 12, 7, 15, -14, (67, 70, 66))
        panel(-12, 12, 13, 15, -14, accent)
        panel(-10, -6, 8, 10, -14, (185, 136, 76))
        for center in model.farthest_first((-7.5, 6.5)):
            left = center - 4.5
            block(left, -9, left + 9, 8, 20, 23,
                  (101, 113, 107), (61, 73, 73), (80, 94, 88))
            panel(left + 1, left + 6, 20, 22, -9, (160, 171, 150))


RAISED_LANDMARKS = range(6)


def draw_mounted_equipment(
    index: int, x: float, y: float, scale: float, view: PerspectiveView,
) -> None:
    """Model the control rack, transformer and coolant capsule on the wall cap."""
    model = LabModel(x, y, scale, view)
    block, panel = model.block, model.panel
    deck = round(40 * scale * LabDepthRoom.HEIGHT) / scale
    base = deck + 4
    frame = (107, 117, 108), (65, 76, 75), (77, 91, 87)
    copper = (177, 130, 72), (127, 81, 48), (154, 106, 61)
    block(-19, -12, 19, 12, deck, base, *frame)
    if index == 0:
        block(-13, -10, 13, 9, base, base + 37, *frame)
        panel(-9, 9, base + 3, base + 31, -10, (32, 41, 44))
        for low in (base + 6, base + 15, base + 24):
            block(-8, -12, 8, -7, low, low + 5, *copper)
            panel(-6, -1, low + 1, low + 3, -12, (216, 181, 112))
        block(-15, -11, 15, 10, base + 36, base + 40, *frame)
    elif index == 1:
        block(-16, -9, 16, 9, base, base + 25, *frame)
        panel(-12, 12, base + 3, base + 21, -9, (36, 45, 47))
        for left in (-11, -7, -3, 1, 5, 9):
            block(left, -12, left + 2, -7, base + 4, base + 20,
                  (145, 162, 147), (103, 121, 120), (74, 91, 93))
        for left in (-19, 14):
            block(left, -7, left + 5, 8, base + 3, base + 23, *copper)
        block(-17, -10, 17, 10, base + 24, base + 29, *copper)
        for left in (-9, 5):
            block(left, -4, left + 4, 4, base + 29, base + 36, *frame)
        block(-10, -4, 10, 3, base + 36, base + 39, *copper)
        panel(5, 10, base + 25, base + 27, -10, (230, 186, 106))
    elif index == 2:
        column = model.octagonal_column
        column(15, 11, base, base + 9, (83, 98, 95), (122, 132, 116))
        column(12, 8, base + 9, base + 43, (38, 132, 131), (75, 183, 166))
        for low in (base + 12, base + 22, base + 32):
            column(12.5, 8.5, low, low + 3, (103, 199, 183), (127, 220, 199))
        for left in (-13, 10):
            block(left, -5, left + 3, 3, base + 9, base + 43, *copper)
        column(15, 11, base + 42, base + 48, (80, 104, 101), (114, 137, 129))
        column(8, 6, base + 48, base + 50, (51, 105, 103), (104, 179, 163))
    elif index == 3:
        block(-19, -12, 19, 9, base, base + 15, *frame)
        panel(-15, 15, base + 4, base + 10, -12, (163, 128, 69))
        block(-13, -9, 11, 7, base + 15, base + 20, *copper)
        for left in (-15, 10):
            block(left, -12, left + 5, 9, base + 17, base + 23, *frame)
    elif index == 4:
        block(-17, -11, 17, 10, base, base + 28, *frame)
        panel(-12, 12, base + 6, base + 22, -11, (64, 45, 56))
        for left in (-10, -2, 6):
            block(left, -13, left + 4, -10, base + 7, base + 20,
                  (158, 113, 107), (129, 78, 78), (99, 66, 73))
        block(-18, -12, 18, 11, base + 26, base + 31, *copper)
    else:
        block(-14, -10, 14, 9, base, base + 36, *frame)
        panel(-10, 10, base + 4, base + 32, -10, (48, 43, 70))
        for low in (base + 8, base + 17, base + 26):
            panel(-7, 7, low, low + 2, -10, (140, 139, 196))
        block(-16, -11, 16, 10, base + 35, base + 39,
              (129, 127, 168), (84, 82, 126), (97, 95, 139))
