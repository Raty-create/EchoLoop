"""Stage-specific materials, scenery, and local environmental animation."""

from __future__ import annotations

from math import sin, tau
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from lab_art import LAB_LANDMARKS_PATH, draw_lab_landmark
from lab_depth import LabDepthRoom, LabModel, draw_facility_prop, draw_workbench, partition_faces
from perspective import PerspectiveView
from surface_geometry import draw_surface
from switch_art import SwitchMark, draw_switch_mark


ASSETS = Path(__file__).parents[1] / "assets"
FLOORS = ASSETS / "lab_zone_floors.png"
LAB_ENTRY_FLOOR = ASSETS / "lab_entry_floor.png"
WALL_CAPS = ASSETS / "lab_zone_wall_caps.png"
WALL_FRONTS = ASSETS / "lab_zone_wall_fronts.png"
EQUIPMENT = ASSETS / "lab_zone_equipment.png"
Region = tuple[int, int, int, int]
PROP_REGIONS = (
    (19, 584, 526, 297), (625, 553, 333, 433), (1114, 558, 375, 456),
    (10, 53, 522, 385), (565, 53, 458, 347), (1118, 26, 331, 474),
)
PROP_HEIGHTS = (29, 58, 55, 38, 37, 73)
SERVICE_PROPS = (0, 5, 3, 1, 4, 2)
MARKING_COLORS = ((173, 151, 104), (147, 120, 160), (108, 177, 184),
                  (205, 176, 107), (205, 159, 101), (140, 132, 205))
CAP_EDGE_COLORS = ((177, 192, 171), (157, 131, 158), (111, 169, 179),
                   (179, 168, 110), (185, 148, 125), (144, 153, 199))


def _material_region(atlas: pico2d.Image, style: int) -> Region:
    row, column = divmod(style, 3)
    width, height = atlas.w // 3, atlas.h // 2
    return column * width + 3, (1 - row) * height + 3, width - 6, height - 6


def _surface_tiles(region: Region, columns: int, rows: int) -> tuple[tuple[Region, ...], ...]:
    """Split a material into source rectangles ordered from the top of the map."""
    left, bottom, width, height = region
    xs = [left + index * width // columns for index in range(columns + 1)]
    ys = [bottom + index * height // rows for index in range(rows + 1)]
    return tuple(
        tuple((x0, ys[row], x1 - x0, ys[row + 1] - ys[row]) for x0, x1 in zip(xs, xs[1:]))
        for row in reversed(range(rows))
    )


class ZoneArt:
    SLIDING_PANEL_HEIGHT = 57

    def __init__(self, style: int, tile_size: int) -> None:
        self._style = style
        self._size = tile_size
        self._scale = tile_size / 40
        self._floor = pico2d.load_image(str(LAB_ENTRY_FLOOR if style == 0 else FLOORS))
        self._entry_service_rail: tuple[Region, ...] = ()
        if style == 0:
            # Reserve the inlaid cable rail for occasional service rows.
            full_floor = (2, 2, self._floor.w - 4, self._floor.h - 4)
            self._entry_service_rail = _surface_tiles(full_floor, 3, 3)[1]
            floor_region = (2, 2, self._floor.w - 4, self._floor.h // 2)
        else:
            floor_region = _material_region(self._floor, style)
        self._floor_regions = _surface_tiles(floor_region, 3, 3)
        self._wall_caps = pico2d.load_image(str(WALL_CAPS))
        self._wall_fronts = pico2d.load_image(str(WALL_FRONTS))
        for atlas in (self._wall_caps, self._wall_fronts):
            sdl.SDL_SetTextureBlendMode(atlas.texture, pico2d.SDL_BLENDMODE_BLEND)
        self._cap_regions = _surface_tiles(_material_region(self._wall_caps, style), 2, 2)
        self._front_regions = _surface_tiles(_material_region(self._wall_fronts, style), 2, 1)[0]
        self._lit_edge = CAP_EDGE_COLORS[style]
        self._shaded_edge = tuple(round(channel * 0.53) for channel in self._lit_edge)
        self._equipment = pico2d.load_image(str(EQUIPMENT))
        self._service = pico2d.load_image(str(LAB_LANDMARKS_PATH))
        self._shadow = pico2d.load_image(str(ASSETS / "character_shadow.png"))
        self._shadow.opacify(0.55)

    def draw_floor(self, x: float, y: float, column: int, row: int, lane: str | None) -> None:
        # Each material repeats over a three-tile square at a readable scale.
        size = self._size
        region = self._floor_regions[row % 3][column % 3]
        if self._entry_service_rail and row % 6 == 3:
            region = self._entry_service_rail[column % 3]
        self._floor.clip_draw(
            *region, round(x), round(y), size, size,
        )
        if lane is not None:
            s = self._scale
            color = MARKING_COLORS[self._style]
            for offset in (-2 * s, 2 * s):
                if lane == "horizontal":
                    pico2d.draw_rectangle(x - 18 * s, y + offset, x + 18 * s, y + offset + s,
                                          *color, filled=True)
                else:
                    pico2d.draw_rectangle(x + offset, y - 18 * s, x + offset + s, y + 18 * s,
                                          *color, filled=True)

    def draw_wall(
        self, x: float, y: float, column: int, row: int, rise: int,
        edges: tuple[bool, bool, bool],
    ) -> None:
        size = self._size
        front, west, east = edges
        if front:
            self._wall_fronts.clip_draw(*self._front_regions[column % 2], x,
                                        y - (size - rise) / 2, size, rise)
        self._wall_caps.clip_draw(*self._cap_regions[row % 2][column % 2],
                                  x, y + rise, size, size)
        bottom = round(y + rise - size / 2)
        top = bottom + size - 1
        if west:
            left = round(x - size / 2)
            pico2d.draw_rectangle(left, bottom, left, top, *self._lit_edge)
        if east:
            right = round(x + size / 2) - 1
            pico2d.draw_rectangle(right, bottom, right, top, *self._shaded_edge)

    def draw_prop(self, x: float, y: float, equipment: bool, elapsed: float, phase: float) -> None:
        s = self._scale
        anchor = y - 11 * s
        self._shadow.clip_draw(654, 259, 863, 208, x + 4 * s, anchor,
                               45 * s, 13 * s)
        if not equipment:
            draw_lab_landmark(self._service, SERVICE_PROPS[self._style], x, anchor, self._size)
            return
        region = PROP_REGIONS[self._style]
        height = PROP_HEIGHTS[self._style] * s
        self._equipment.clip_draw(*region, x, anchor + height / 2,
                                  height * region[2] / region[3], height)
        self._draw_activity(x, anchor, elapsed + phase)

    def draw_lab_partition(
        self, x: float, y: float, column: int, row: int,
        edges: tuple[bool, bool, bool], opacity: float, view: PerspectiveView | None = None,
    ) -> None:
        alpha = round(255 * opacity)
        texture_region = self._front_regions[column % 2]
        rim = max(1, round(self._scale)) / self._size
        faces = partition_faces(x, y, self._size, edges, view)
        fl, fr, br, bl = faces.top

        def inset(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float]:
            return start[0] + (end[0] - start[0]) * rim, start[1] + (end[1] - start[1]) * rim

        if alpha < 255:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            if faces.side is not None:
                draw_surface(faces.side, (155, 171, 171), alpha, self._wall_fronts, texture_region)
            if faces.front is not None:
                draw_surface(faces.front, (242, 245, 236), alpha, self._wall_fronts, texture_region)
            draw_surface(faces.top, (255, 255, 255),
                         alpha, self._wall_caps, self._cap_regions[row % 2][column % 2])
            if faces.front is not None:
                draw_surface((fl, fr, inset(fr, br), inset(fl, bl)),
                             self._lit_edge, alpha)
            if edges[2]:
                draw_surface((inset(fr, fl), fr, br, inset(br, bl)),
                             self._shaded_edge, alpha)
        finally:
            if alpha < 255:
                sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_NONE)

    def draw_lab_workbench(self, x: float, y: float, view: PerspectiveView | None = None) -> None:
        scale = self._scale
        self._shadow.clip_draw(654, 259, 863, 208, x + 5 * scale, y - 12 * scale,
                               47 * scale, 20 * scale)
        draw_workbench(x, y, scale, view)

    def draw_lab_prop(
        self, x: float, y: float, equipment: bool, elapsed: float, phase: float, view: PerspectiveView,
        beside_wall: bool = False,
    ) -> None:
        scale = self._scale * (0.90 if beside_wall else 1.0)
        self._shadow.clip_draw(654, 259, 863, 208, x + 4 * scale, y - 12 * scale,
                               45 * scale, 18 * scale)
        draw_facility_prop(x, y, scale, equipment, elapsed, phase, view, self._lit_edge)

    def draw_slide_track(
        self, x: float, y: float, view: PerspectiveView, mark: SwitchMark | None, opened: bool,
    ) -> None:
        model = LabModel(x, y, self._scale, view)
        guide = self._lit_edge, (77, 94, 98), self._shaded_edge
        for left in (-20, 17):
            model.block(left, -20, left + 3, 20, 0, 2, *guide)
        if mark is not None:
            model.block(16, -22, 24, -16, 0, 15, *guide)
            px, py = model.point(20, -21, 13)
            draw_switch_mark(px, py, self._scale, mark, opened)

    def draw_sliding_panel(self, x: float, y: float, depth: float, view: PerspectiveView) -> None:
        model = LabModel(x, y, self._scale, view)
        height = self.SLIDING_PANEL_HEIGHT / LabDepthRoom.Z_SCALE
        visible_depth = depth / self._scale
        model.block(-20, 0, 20, visible_depth, 0, height,
                    self._lit_edge, (105, 121, 122), self._shaded_edge)
        surface = tuple(model.point(dx, dy, height)
                        for dx, dy in ((-20, 0), (20, 0), (20, visible_depth), (-20, visible_depth)))
        src_x, src_y, src_w, src_h = self._cap_regions[0][0]
        visible_src_h = max(1, round(src_h * visible_depth / 40))
        draw_surface(surface, (236, 248, 246), image=self._wall_caps,
                     region=(src_x, src_y, src_w, visible_src_h))
        model.panel(-17, 17, 3, height - 3, 0, (64, 79, 86))
        for left in (-14, -4, 6):
            model.panel(left, left + 8, 5, height - 5, 0, (91, 106, 107))
        model.panel(-18, 18, height - 7, height - 5, 0, self._lit_edge)

    def _draw_activity(self, x: float, y: float, time: float) -> None:
        s = self._scale

        def detail(left: float, bottom: float, width: float, height: float, color: tuple[int, int, int]) -> None:
            pico2d.draw_rectangle(
                round(x + left * s), round(y + bottom * s),
                round(x + (left + width) * s), round(y + (bottom + height) * s),
                *color, filled=True,
            )

        match self._style:
            case 0:
                detail(-19, 20 + (time * 4) % 4, 7, 1, (233, 165, 78))
            case 1:
                for lamp in range(3):
                    center = (lamp - 1) * 12
                    if (int(time * 5) - lamp) % 5 < 3:
                        detail(center - 3, 25, 5, 1, (232, 145, 199))
                    angle = time * (2 + lamp) + lamp
                    detail(center + 3 * sin(angle), 42 + 3 * sin(angle + tau / 4),
                           1, 1, (211, 174, 128))
            case 2:
                for index in range(3):
                    bubble = (time * 0.57 + index / 3) % 1
                    detail(-7 + 4 * sin(bubble * tau + index), 17 + 9 * bubble,
                           1, 1, (126, 215, 205))
            case 3:
                for index in range(3):
                    spark = (time * 1.2 + index * 0.037) % 2
                    if spark < 0.45:
                        detail(2 + spark * (20 + 8 * index), 24 + 26 * spark - 45 * spark * spark,
                               1, 1, (238, 170, 81))
            case 4:
                if time % 1.8 < 1.05:
                    detail(10, 17, 5, 1, (235, 162, 65))
            case 5:
                pulse = (sin(time * 2.7) + 1) / 2
                for band in range(3):
                    detail(-4, 27 + band * 13, 7, 1,
                           (102 + round(46 * pulse), 104 + round(50 * pulse), 216))

    def draw_liquid(
        self, x: float, y: float, banks: tuple[bool, bool, bool, bool], elapsed: float, phase: float,
    ) -> None:
        s, half = self._scale, self._size / 2
        left, right, bottom, top = x - half, x + half, y - half, y + half
        core = self._style == 5
        base = (32, 31, 65) if core else (21, 51, 64)
        lining = (76, 75, 117) if core else (53, 107, 116)
        pico2d.draw_rectangle(left, bottom, right, top, *base, filled=True)
        for index in range(3):
            current = (elapsed * 0.46 + index / 3 + phase * 0.41) % 1
            brightness = sin(current * tau / 2)
            if brightness > 0.35:
                px = left + (7 + 7 * index) * s
                py = bottom + (4 + 32 * current) * s
                color = (round(47 + 29 * brightness), 58, 103) if core else (
                    35, round(94 + 37 * brightness), round(113 + 40 * brightness))
                pico2d.draw_rectangle(px, py, px + (10 - 2 * index) * s, py + s, *color, filled=True)
        north, east, south, west = banks
        if north:
            pico2d.draw_rectangle(left, top - 3 * s, right, top, *lining, filled=True)
        if east:
            pico2d.draw_rectangle(right - 3 * s, bottom, right, top, *lining, filled=True)
        if south:
            pico2d.draw_rectangle(left, bottom, right, bottom + 3 * s, *lining, filled=True)
        if west:
            pico2d.draw_rectangle(left, bottom, left + 3 * s, top, *lining, filled=True)
