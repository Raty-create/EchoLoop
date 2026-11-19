"""Sprite regions for the time research lab's interactive objects."""

from pathlib import Path

import pico2d

LAB_OBJECTS_PATH = Path(__file__).parents[1] / "assets" / "lab_objects.png"
LAB_FIXTURES_PATH = LAB_OBJECTS_PATH.with_name("lab_fixtures.png")

# SDL source rectangles exclude the transparent gutters in the generated atlas.
OBJECT_REGIONS = (
    (56, 786, 251, 180), (418, 786, 250, 180),      # horizontal door
    (821, 758, 168, 252), (1179, 759, 176, 254),    # vertical door
    (104, 498, 154, 88), (467, 512, 154, 87), (828, 498, 154, 88),
    (1156, 473, 223, 127), (70, 110, 223, 128),     # switch
    (432, 68, 223, 221), (794, 68, 222, 221),       # exit
    (1172, 88, 191, 188),                         # trap
)

# Display sizes at the default 40-pixel tile size.
OBJECT_SIZES = (
    (40, 29), (40, 29), (27, 40), (27, 40),
    (25, 14), (25, 14), (25, 14),
    (34, 19), (34, 19), (35, 35), (35, 35), (30, 30),
)

FIXTURE_REGIONS = ((181, 180, 356, 365), (907, 180, 358, 365), (1636, 179, 357, 366))


def draw_lab_object(
    atlas: pico2d.Image, index: int, x: float, y: float, tile_size: int
) -> None:
    width, height = OBJECT_SIZES[index]
    scale = tile_size / 40
    lift = 2 if index == 5 else 0
    atlas.clip_draw(
        *OBJECT_REGIONS[index], x, y + lift * scale, width * scale, height * scale
    )


def draw_lab_fixture(atlas: pico2d.Image, index: int, x: float, y: float, tile_size: int) -> None:
    panel_size = tile_size * 0.82
    atlas.clip_draw(*FIXTURE_REGIONS[index], x, y, panel_size, panel_size)
