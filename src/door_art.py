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
        opened: bool, layer: WorldLayer | None,
    ) -> None:
        s = self._scale
        foreground = layer if layer is not None else WorldLayer()
        color = self.OPEN_LIGHT if opened else self.CLOSED_LIGHT
        if horizontal:
            self._draw_rail(x, y, rotation=0)
            if not opened:
                foreground.add(world_y - 7 * s, self._draw_shutter, x, y - 7 * s, True)
            for side in (-1, 1):
                foreground.add(
                    world_y - 8 * s, self._draw_jamb, x + side * 17 * s, y - 8 * s, color,
                )
        else:
            self._draw_rail(x, y, rotation=pi / 2)
            if not opened:
                # Seat the face on the raised lip of the southern wall.
                foreground.add(world_y - 15 * s, self._draw_shutter, x, y - 5 * s, False)
            for side in (-1, 1):
                offset = side * 17 * s
                foreground.add(world_y + offset, self._draw_jamb, x, y + offset, color)
        if layer is None:
            foreground.draw()

    def _draw_rail(self, x: float, y: float, *, rotation: float) -> None:
        s = self._scale
        self._atlas.clip_composite_draw(*self.RAIL, rotation, "none", x, y, 40 * s, 6 * s)

    def _draw_shutter(self, x: float, base_y: float, horizontal: bool) -> None:
        s = self._scale
        if horizontal:
            region, width, height = self.HORIZONTAL_SHUTTER, 37, 24
        else:
            region, width, height = self.VERTICAL_SHUTTER, 25, 40
        self._atlas.clip_draw(*region, x, base_y + height * s / 2, width * s, height * s)

    def _draw_jamb(self, x: float, base_y: float, color: tuple[int, int, int]) -> None:
        s = self._scale
        self._atlas.clip_draw(*self.JAMB, x, base_y + 14 * s, 12 * s, 28 * s)
        pico2d.draw_rectangle(
            x - s, base_y + 14 * s, x + s, base_y + 19 * s, *color, filled=True,
        )
