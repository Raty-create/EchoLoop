"""Readable papers left on desks in the research facility."""

from dataclasses import dataclass

import pico2d
from lab_depth import LabDepthRoom, LabModel
from perspective import PerspectiveView


@dataclass(frozen=True)
class ClueDocument:
    title: str
    lines: tuple[str, ...]
    header: str = "연구 시설 내부 기록"


def draw_clue_desk(x: float, y: float, scale: float, view: PerspectiveView | None = None) -> None:
    if view is not None:
        model = LabModel(x, y, scale, view)
        legs = (129, 106, 83), (83, 64, 53), (97, 77, 60)
        for left in (-15, 11):
            for front in (-12, 8):
                model.block(left, front, left + 4, front + 4, 0, 18, *legs)
        model.block(-17, -14, 17, 14, 17, 21, (164, 131, 94), (111, 79, 58), (129, 97, 71))
        model.block(-6, -7, 7, 7, 21, 22, (246, 229, 185), (173, 153, 122), (204, 183, 147))
        for front in (-3, 2):
            model.block(-3, front, 3, front + 1, 22, 22.2,
                        (109, 88, 73), (109, 88, 73), (109, 88, 73))
        return
    def fill(left: int, bottom: int, right: int, top: int, color: tuple[int, int, int]) -> None:
        pico2d.draw_rectangle(
            x + left * scale, y + bottom * scale, x + right * scale, y + top * scale,
            *color, filled=True,
        )

    fill(-17, -10, 17, 14, (26, 23, 25))
    fill(-14, -9, -10, -4, (82, 66, 57))
    fill(10, -9, 14, -4, (82, 66, 57))
    fill(-16, -5, 16, 0, (114, 81, 54))
    fill(-16, 0, 16, 14, (146, 109, 76))
    fill(-15, 13, 15, 14, (199, 160, 112))
    fill(-5, 1, 8, 12, (95, 78, 65))
    fill(-6, 2, 7, 13, (244, 228, 181))
    fill(-6, 11, 7, 12, (171, 113, 78))
    fill(-3, 8, 4, 8, (110, 88, 77))
    fill(-3, 5, 2, 5, (110, 88, 77))
    fill(9, 3, 10, 11, (57, 53, 65))


def draw_clue_prompt(
    desk_x: float, desk_y: float, view: PerspectiveView | None = None, scale: float = 1.0,
) -> None:
    """Put a high-contrast keycap beside the paper on a nearby desk."""
    if view is None:
        x, y = round(desk_x + 20), round(desk_y + 9)
    else:
        px, py = view.raised_point(desk_x + 19 * scale, desk_y, 22 * scale * LabDepthRoom.Z_SCALE)
        x, y = round(px), round(py)
    pico2d.draw_rectangle(x - 10, y - 11, x + 10, y + 9, 25, 25, 33, filled=True)
    pico2d.draw_rectangle(x - 8, y - 8, x + 8, y + 8, 247, 228, 178, filled=True)
    pico2d.draw_rectangle(x - 7, y - 7, x + 7, y - 6, 178, 137, 93, filled=True)
    ink = (46, 36, 37)
    pico2d.draw_rectangle(x - 3, y - 4, x - 2, y + 5, *ink, filled=True)
    pico2d.draw_rectangle(x - 2, y + 4, x + 4, y + 5, *ink, filled=True)
    pico2d.draw_rectangle(x - 2, y, x + 2, y + 1, *ink, filled=True)
