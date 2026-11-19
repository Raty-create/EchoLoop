"""Low top-down blast doors built from separate rails, shutters, and jambs."""

from __future__ import annotations

from math import pi
from pathlib import Path

import pico2d

from world_layer import WorldLayer


class DoorArt:
    ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_blast_doors.png"
    HORIZONTAL_SHUTTER = (25, 769, 577, 291)
    VERTICAL_SHUTTER = (799, 644, 284, 583)
    JAMB = (192, 36, 242, 554)
    RAIL = (633, 261, 611, 100)
    CLOSED_LIGHT = (241, 161, 81)
    OPEN_LIGHT = (135, 241, 191)

    def __init__(self, tile_size: int) -> None:
        self._atlas = pico2d.load_image(str(self.ATLAS_PATH))
        self._scale = tile_size / 40

    def draw(
        self, x: float, y: float, world_y: float, *, horizontal: bool,
        open_fraction: float, layer: WorldLayer | None,
    ) -> None:
        s = self._scale
        foreground = layer if layer is not None else WorldLayer()
        color = self.OPEN_LIGHT if open_fraction == 1.0 else self.CLOSED_LIGHT
        if horizontal:
            self._draw_rail(x, y, rotation=0)
            # The storage rail and panel are mounted over the eastern wall cap.
            rail_depth = world_y - 21 * s
            foreground.add(rail_depth, self._draw_rail, x + 38 * s, y + 5 * s, 0)
            foreground.add(
                rail_depth, self._draw_shutter,
                self.HORIZONTAL_SHUTTER, x + 38 * s * open_fraction, y + 5 * s, 37, 24,
            )
            for side in (-1, 1):
                foreground.add(
                    world_y - 22 * s, self._draw_jamb, x + side * 17 * s, y - 8 * s, color,
                )
        else:
            self._draw_rail(x, y, rotation=pi / 2)
            # Sit just in front of the northern wall so it cannot hide the parked shutter.
            rail_depth = world_y + 18 * s
            foreground.add(rail_depth, self._draw_rail, x, y + 55 * s, pi / 2)
            foreground.add(
                rail_depth, self._draw_shutter,
                self.VERTICAL_SHUTTER, x, y + (15 + 40 * open_fraction) * s, 25, 40,
            )
            for side in (-1, 1):
                offset = side * 17 * s
                foreground.add(world_y + offset, self._draw_jamb, x, y + offset, color)
        if layer is None:
            foreground.draw()

    def _draw_rail(self, x: float, y: float, rotation: float) -> None:
        s = self._scale
        self._atlas.clip_composite_draw(*self.RAIL, rotation, "none", x, y, 40 * s, 6 * s)

    def _draw_shutter(
        self, region: tuple[int, int, int, int], x: float, y: float, width: int, height: int,
    ) -> None:
        s = self._scale
        self._atlas.clip_draw(*region, x, y, width * s, height * s)

    def _draw_jamb(self, x: float, base_y: float, color: tuple[int, int, int]) -> None:
        s = self._scale
        self._atlas.clip_draw(*self.JAMB, x, base_y + 14 * s, 12 * s, 28 * s)
        pico2d.draw_rectangle(
            x - s, base_y + 14 * s, x + s, base_y + 19 * s, *color, filled=True,
        )
