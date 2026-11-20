"""Raised surfaces, laboratory equipment, and wall fading for Stage 1."""

from __future__ import annotations

from dataclasses import dataclass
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
        self._wall_positions = {
            tile: (*tile_map.position_for_tile(tile), tile_map.wall_edges(*tile))
            for tile in tile_map._find_tiles(tile_map.WALL)
        }
        self.wall_opacity = dict.fromkeys(self._wall_positions, 1.0)
        self._player: Player | None = None
        self._elapsed = 0.0

    def opacity_at(self, column: int, row: int, whole_stage: bool) -> float | None:
        if whole_stage or (7 <= column <= 13 and 4 <= row <= 8):
            return self.wall_opacity.get((column, row))
        return None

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
        for tile, (wall_x, wall_y, edges) in self._wall_positions.items():
            current = self.wall_opacity[tile]
            coverage = 0.0
            if (self.opacity_at(*tile, perspective is not None) is not None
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
            self.wall_opacity[tile] = current + max(-step, min(step, target - current))


class _LabModel:
    def __init__(self, x: float, y: float, scale: float, view: PerspectiveView | None) -> None:
        self.x, self.y, self.scale, self.view = x, y, scale, view
        self._show_east = view is not None and x < view.viewport_width / 2

    def point(self, dx: float, dy: float, height: float) -> Point:
        scale = self.scale
        if self.view is not None:
            return self.view.raised_point(self.x + dx * scale, self.y + dy * scale,
                                          height * scale * LabDepthRoom.Z_SCALE)
        return self.x + (dx + height * 0.21) * scale, self.y + (dy + height) * scale

    def block(self,
        left: float, front: float, right: float, back: float, bottom: float, top: float,
        surface: Color, face: Color, side: Color,
    ) -> None:
        point = self.point
        lf, rf = point(left, front, bottom), point(right, front, bottom)
        lb = point(left, back, bottom)
        lt, rt = point(left, front, top), point(right, front, top)
        lbt, rbt = point(left, back, top), point(right, back, top)
        if self._show_east:
            draw_surface((rf, point(right, back, bottom), rbt, rt), side)
        else:
            draw_surface((lb, lf, lt, lbt), side)
        draw_surface((lf, rf, rt, lt), face)
        draw_surface((lt, rt, rbt, lbt), surface)

    def panel(self,
        left: float, right: float, low: float, high: float, front: float, color: Color,
    ) -> None:
        point = self.point
        draw_surface((point(left, front, low), point(right, front, low),
                      point(right, front, high), point(left, front, high)), color)


def draw_workbench(x: float, y: float, scale: float, view: PerspectiveView | None = None) -> None:
    """Build a steel lab bench with raised cabinetry and a terminal."""
    model = _LabModel(x, y, scale, view)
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
    view: PerspectiveView,
) -> None:
    """Build power units and service carts with distinct footprints and heights."""
    model = _LabModel(x, y, scale, view)
    block, panel = model.block, model.panel
    block(-17, -16, 17, 13, 0, 4, (75, 84, 81), (36, 46, 47), (53, 64, 65))
    if equipment:
        block(-17, -15, 17, 13, 4, 22, (145, 158, 150), (84, 101, 103), (102, 119, 117))
        block(-17, -15, 17, 13, 22, 26, (178, 185, 166), (144, 147, 127), (157, 167, 151))
        block(-14, -10, 4, 9, 26, 37, (132, 153, 145), (60, 84, 84), (86, 112, 108))
        panel(-11, 1, 28, 34, -10, (29, 45, 49))
        lamp = (123, 211, 174) if (elapsed * 1.6 + phase) % 1 < 0.72 else (61, 106, 96)
        panel(-8, -3, 30, 32, -10, lamp)
        panel(-14, 14, 5, 7, -15, (50, 65, 66))
        panel(-13, -3, 11, 14, -15, (204, 155, 80) if phase < 0.5 else (161, 179, 160))
        for low in (10, 13, 16):
            panel(3, 13, low, low + 1, -15, (53, 67, 72))
        for left in (8, 12):
            block(left, -8, left + 2, 9, 26, 28,
                  (122, 134, 123), (70, 91, 91), (97, 114, 106))
    else:
        block(-15, -14, 15, 12, 4, 17, (142, 133, 108), (91, 84, 73), (113, 105, 89))
        block(-17, -15, 17, 13, 17, 20, (163, 154, 127), (129, 118, 93), (142, 132, 110))
        panel(-12, 12, 7, 15, -14, (67, 70, 66))
        panel(-12, 12, 13, 15, -14, (201, 152, 84))
        panel(-10, -6, 8, 10, -14, (185, 136, 76))
        for left in (-12, 2):
            block(left, -9, left + 9, 8, 20, 23,
                  (101, 113, 107), (61, 73, 73), (80, 94, 88))
            panel(left + 1, left + 6, 20, 22, -9, (160, 171, 150))


def draw_exit_surround(x: float, threshold: float, scale: float, view: PerspectiveView) -> None:
    """Give the animated exit a recessed frame with raised steel supports."""
    model = _LabModel(x, threshold, scale, view)
    steel = (117, 143, 136), (60, 82, 83), (84, 109, 104)
    for left, right in ((-31, -24), (24, 31)):
        model.block(left, 0, right, 15, 0, 49, *steel)
    model.block(-31, 0, 31, 15, 49, 55, *steel)
