"""Shared shaft framing and the freight platform's moving deck."""

from __future__ import annotations

import pico2d

from camera import Camera
from lab_depth import LabModel
from perspective import PerspectiveView


def draw_lift(
    view: Camera, bottom: tuple[float, float], top: tuple[float, float],
    pose: float, powered: bool,
) -> None:
    x, low = view.world_to_screen(*bottom)
    _, high = view.world_to_screen(*top)
    deck = low + (high - low) * pose
    pico2d.draw_rectangle(x - 31, low - 21, x + 31, high + 21, 21, 25, 35, filled=True)
    pico2d.draw_rectangle(x - 26, low - 21, x + 26, high + 21, 13, 18, 26, filled=True)
    # Crossbars and fixed guide rails give the platform a stationary reference.
    for y in range(round(low) + 20, round(high), 23):
        pico2d.draw_rectangle(x - 26, y, x + 26, y + 3, 45, 49, 64, filled=True)
    for rail in (x - 24, x + 24):
        pico2d.draw_rectangle(rail - 2, low - 20, rail + 2, high + 20, 97, 103, 124, filled=True)
        pico2d.draw_rectangle(rail, low - 20, rail + 1, high + 20, 151, 150, 168, filled=True)
    lamp = (120, 211, 178) if powered else (188, 126, 87)
    for y, landed in ((low, pose == 0), (high, pose == 1)):
        for edge in (x - 27, x + 27):
            pico2d.draw_rectangle(edge - 4, y - 16, edge + 4, y + 16, 60, 56, 64, filled=True)
            pico2d.draw_rectangle(edge - 3, y - 5, edge + 3, y + 5,
                                  *(lamp if landed else (99, 76, 73)), filled=True)
    model = LabModel(x, deck, 1, view if isinstance(view, PerspectiveView) else None)
    steel = (104, 123, 137)
    model.block(-20, -19, 20, 19, -7, 0, steel, (57, 68, 83), (77, 89, 101))
    for offset in (-12, -6, 0, 6, 12):
        pico2d.draw_rectangle(x - 15, deck + offset, x + 15, deck + offset + 1,
                              143, 153, 166, filled=True)
    for edge in (-19, 14):
        for stripe in (-15, -5, 5, 15):
            pico2d.draw_rectangle(x + edge, deck + stripe, x + edge + 5, deck + stripe + 3,
                                  223, 171, 85, filled=True)
