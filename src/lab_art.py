"""Sprite regions for the time research lab's interactive objects."""

from pathlib import Path

import pico2d

LAB_OBJECTS_PATH = Path(__file__).parents[1] / "assets" / "lab_bunker_objects.png"
KEY_REGION = (48, 488, 267, 118)
SWITCH_REGIONS = ((1155, 449, 225, 196), (68, 86, 226, 197))


WALL_LANDMARKS = {
    1: ((10, 2, 0), (29, 22, 3), (56, 3, 1), (12, 38, 2)),
    2: ((9, 3, 1), (33, 37, 0), (73, 18, 4)),
    3: ((8, 3, 0), (11, 20, 2), (36, 18, 1), (54, 13, 5)),
    4: ((8, 20, 3), (24, 22, 1), (56, 17, 2), (48, 40, 4)),
    5: ((11, 23, 0), (21, 4, 1), (32, 42, 3), (53, 21, 4)),
    6: ((9, 7, 0), (22, 8, 1), (32, 8, 3), (45, 21, 2)),
}


def draw_lab_switch(
    atlas: pico2d.Image, x: float, y: float, tile_size: int, active: bool,
) -> None:
    scale = tile_size / 40
    atlas.clip_draw(*SWITCH_REGIONS[active], x, y, 32 * scale, 28 * scale)
