"""Matching switch symbols for the floor controls and their door frames."""

from enum import Enum, auto

import pico2d


class SwitchMark(Enum):
    PRESSURE_DIAMOND = auto()
    PRESSURE = auto()
    DIAMOND = auto()
    RING = auto()
    TRIANGLE = auto()
    SQUARE = auto()
    SEQUENCE_GATE = auto()
    LINKED_A = auto()
    LINKED_B = auto()
    LINKED_C = auto()
    LINKED_GATE = auto()
    ROUTER = auto()


_SEQUENCE = (222, 176, 255)
_LINKED = (165, 235, 136)
_MARKS = {
    SwitchMark.PRESSURE_DIAMOND: ((255, 190, 102), ((0, -3, 0, 3), (-1, -2, 1, 2),
                                                   (-2, -1, 2, 1), (-3, 0, 3, 0))),
    SwitchMark.PRESSURE: ((132, 223, 252), ((-3, 1, 3, 2), (-3, -2, 3, -1))),
    SwitchMark.DIAMOND: (_SEQUENCE, ((0, -3, 0, 3), (-1, -2, 1, 2),
                                     (-2, -1, 2, 1), (-3, 0, 3, 0))),
    SwitchMark.RING: (_SEQUENCE, ((-1, 3, 1, 3), (-1, -3, 1, -3),
                                   (-3, -1, -3, 1), (3, -1, 3, 1),
                                   (-2, -2, -2, -2), (2, -2, 2, -2),
                                   (-2, 2, -2, 2), (2, 2, 2, 2))),
    SwitchMark.TRIANGLE: (_SEQUENCE, ((0, 0, 0, 3), (-1, -1, 1, 1),
                                       (-2, -2, 2, -1), (-3, -3, 3, -3))),
    SwitchMark.SQUARE: (_SEQUENCE, ((-3, -3, 3, 3),)),
    SwitchMark.SEQUENCE_GATE: (_SEQUENCE, ((-4, 0, 3, 0), (1, 2, 1, 2), (2, 1, 2, 1),
                                           (2, -1, 2, -1), (1, -2, 1, -2))),
    SwitchMark.LINKED_A: (_LINKED, ((-2, -3, -2, 2), (2, -3, 2, 2), (-1, 3, 1, 3),
                                   (-1, 0, 1, 0))),
    SwitchMark.LINKED_B: (_LINKED, ((-2, -3, -2, 3), (-1, 3, 1, 3), (2, 1, 2, 2),
                                   (-1, 0, 1, 0), (2, -2, 2, -1), (-1, -3, 1, -3))),
    SwitchMark.LINKED_C: (_LINKED, ((-2, -2, -2, 2), (-1, 3, 2, 3), (-1, -3, 2, -3))),
    SwitchMark.LINKED_GATE: (_LINKED, ((-4, -2, -4, 2), (-3, -2, -2, -2), (-3, 2, -2, 2),
                                      (-1, -2, -1, 2), (1, -2, 1, 2), (2, -2, 3, -2),
                                      (2, 2, 3, 2), (4, -2, 4, 2), (-2, 0, 2, 0))),
    SwitchMark.ROUTER: ((251, 196, 114), ((0, -3, 0, 0), (-1, 1, -1, 1),
                                         (1, 1, 1, 1), (-3, 2, -2, 2), (2, 2, 3, 2))),
}


def draw_switch_mark(
    x: float, y: float, scale: float, mark: SwitchMark, active: bool,
) -> None:
    def fill(left: float, bottom: float, right: float, top: float, color: tuple[int, int, int]) -> None:
        pico2d.draw_rectangle(
            x + left * scale, y + bottom * scale, x + right * scale, y + top * scale,
            *color, filled=True,
        )

    accent, strokes = _MARKS[mark]
    fill(-7, -6, 7, 6, (21, 29, 36))
    fill(-6, -5, 6, 5, accent if active else (117, 132, 144))
    fill(-5, -4, 5, 4, (64, 63, 53) if active else (40, 50, 62))
    for stroke in strokes:
        fill(*stroke, accent)
