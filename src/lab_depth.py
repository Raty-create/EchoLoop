"""Raised lab surfaces and obstruction fading for the Stage 1 test room."""

from __future__ import annotations

from typing import TYPE_CHECKING

from surface_geometry import Color, Point, draw_surface

if TYPE_CHECKING:
    from perspective import PerspectiveView
    from stages.tile_map import TileMap

class LabDepthRoom:
    """Fade the raised wall tiles that overlap the player from the front."""

    WORKBENCH = (10, 6)
    HEIGHT = 0.76
    TOP_SHIFT = 0.16
    Z_SCALE = 2.0
    MIN_OPACITY = 0.23
    FADE_PER_SECOND = 4.8

    def __init__(self, tile_map: TileMap) -> None:
        self._size = tile_map.tile_size
        self._wall_positions = {
            tile: tile_map.position_for_tile(tile)
            for tile in tile_map._find_tiles(tile_map.WALL)
            if 7 <= tile[0] <= 13 and 4 <= tile[1] <= 8
        }
        self.wall_opacity = dict.fromkeys(self._wall_positions, 1.0)

    def update(self, foot_x: float, foot_y: float, delta_time: float) -> None:
        half = self._size / 2
        step = delta_time * self.FADE_PER_SECOND
        for tile, (x, y) in self._wall_positions.items():
            lateral = (foot_x - x - self._size * self.TOP_SHIFT / 2) / self._size
            behind = (foot_y - y - half) / self._size
            horizontal = min(1.0, max(0.0, (0.96 - abs(lateral)) / 0.3))
            depth = min(1.0, max(0.0, (behind + 0.1) / 0.2),
                        max(0.0, (self.HEIGHT + 0.1 - behind) / 0.3))
            target = 1.0 - (1.0 - self.MIN_OPACITY) * horizontal * depth
            current = self.wall_opacity[tile]
            self.wall_opacity[tile] = (
                current + max(-step, min(step, target - current)) if step > 0 else target
            )


def draw_workbench(x: float, y: float, scale: float, view: PerspectiveView | None = None) -> None:
    """Build a steel lab bench with raised cabinetry and a terminal."""
    def point(dx: float, dy: float, height: float) -> Point:
        if view is not None:
            return view.raised_point(x + dx * scale, y + dy * scale,
                                     height * scale * LabDepthRoom.Z_SCALE)
        return x + (dx + height * 0.21) * scale, y + (dy + height) * scale

    def block(
        left: float, front: float, right: float, back: float, bottom: float, top: float,
        surface: Color, face: Color, side: Color,
    ) -> None:
        lf, rf = point(left, front, bottom), point(right, front, bottom)
        lb = point(left, back, bottom)
        lt, rt = point(left, front, top), point(right, front, top)
        lbt, rbt = point(left, back, top), point(right, back, top)
        if view is not None and x < view.viewport_width / 2:
            rb, rbb = point(right, back, bottom), point(right, back, top)
            draw_surface((rf, rb, rbb, rt), side)
        else:
            draw_surface((lb, lf, lt, lbt), side)
        draw_surface((lf, rf, rt, lt), face)
        draw_surface((lt, rt, rbt, lbt), surface)

    def panel(
        left: float, right: float, low: float, high: float, front: float, color: Color,
    ) -> None:
        draw_surface((point(left, front, low), point(right, front, low),
                      point(right, front, high), point(left, front, high)), color)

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
