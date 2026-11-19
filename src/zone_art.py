"""Stage-specific materials, scenery, and local environmental animation."""

from __future__ import annotations

from math import sin, tau
from pathlib import Path

import pico2d

from lab_art import LAB_LANDMARKS_PATH, draw_lab_landmark


ASSETS = Path(__file__).parents[1] / "assets"
FLOORS = ASSETS / "lab_zone_floors.png"
EQUIPMENT = ASSETS / "lab_zone_equipment.png"
PROP_REGIONS = (
    (19, 584, 526, 297), (625, 553, 333, 433), (1114, 558, 375, 456),
    (10, 53, 522, 385), (565, 53, 458, 347), (1118, 26, 331, 474),
)
PROP_HEIGHTS = (29, 58, 55, 38, 37, 73)
SERVICE_PROPS = (0, 5, 3, 1, 4, 2)
MARKING_COLORS = ((173, 151, 104), (147, 120, 160), (108, 177, 184),
                  (205, 176, 107), (205, 159, 101), (140, 132, 205))


class ZoneArt:
    def __init__(self, style: int, tile_size: int) -> None:
        self._style = style
        self._size = tile_size
        self._scale = tile_size / 40
        self._floor = pico2d.load_image(str(FLOORS))
        self._equipment = pico2d.load_image(str(EQUIPMENT))
        self._service = pico2d.load_image(str(LAB_LANDMARKS_PATH))
        self._shadow = pico2d.load_image(str(ASSETS / "character_shadow.png"))
        self._shadow.opacify(0.55)

    def draw_floor(self, x: float, y: float, column: int, row: int, lane: str | None) -> None:
        # Each material repeats over a three-tile square at a readable scale.
        atlas_row, atlas_column = divmod(self._style, 3)
        width, height = self._floor.w // 3 - 6, self._floor.h // 2 - 6
        spread = 3
        sub_x, sub_y = column % spread, spread - 1 - row % spread
        left, right = sub_x * width // spread, (sub_x + 1) * width // spread
        bottom, top = sub_y * height // spread, (sub_y + 1) * height // spread
        atlas_x = atlas_column * (width + 6) + 3
        atlas_y = (1 - atlas_row) * (height + 6) + 3
        size = self._size
        self._floor.clip_draw(
            atlas_x + left, atlas_y + bottom, right - left, top - bottom,
            round(x), round(y), size, size,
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
