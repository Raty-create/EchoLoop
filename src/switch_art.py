"""Matching switch symbols for the floor controls and their door frames."""

from enum import Enum, auto

import pico2d


class SwitchMark(Enum):
    TOGGLE = auto()
    PRESSURE = auto()


def draw_switch_mark(
    x: float, y: float, scale: float, mark: SwitchMark, active: bool,
) -> None:
    def fill(left: float, bottom: float, right: float, top: float, color: tuple[int, int, int]) -> None:
        pico2d.draw_rectangle(
            x + left * scale, y + bottom * scale, x + right * scale, y + top * scale,
            *color, filled=True,
        )

    accent = (255, 190, 102) if mark is SwitchMark.TOGGLE else (132, 223, 252)
    fill(-7, -6, 7, 6, (21, 29, 36))
    fill(-6, -5, 6, 5, accent if active else (117, 132, 144))
    fill(-5, -4, 5, 4, (64, 63, 53) if active else (40, 50, 62))
    if mark is SwitchMark.TOGGLE:
        fill(0, -3, 0, 3, accent)
        fill(-1, -2, 1, 2, accent)
        fill(-2, -1, 2, 1, accent)
        fill(-3, 0, 3, 0, accent)
    else:
        fill(-3, 1, 3, 2, accent)
        fill(-3, -2, 3, -1, accent)
