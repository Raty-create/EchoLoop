"""Sprite regions for the time research lab's interactive objects."""

from pathlib import Path

import pico2d

LAB_OBJECTS_PATH = Path(__file__).parents[1] / "assets" / "lab_bunker_objects.png"
LAB_FIXTURES_PATH = LAB_OBJECTS_PATH.with_name("lab_fixtures.png")
LAB_LANDMARKS_PATH = LAB_OBJECTS_PATH.with_name("lab_depth_equipment.png")

# SDL source rectangles exclude the transparent gutters in the generated atlas.
OBJECT_REGIONS = (
    (16, 754, 331, 207), (378, 754, 331, 207),      # horizontal door
    (800, 754, 213, 286), (1161, 754, 213, 287),    # vertical door
    (48, 488, 267, 118), (411, 502, 267, 118), (773, 488, 267, 118),
    (1155, 449, 225, 196), (68, 86, 226, 197),      # switch
    (401, 54, 284, 285), (763, 54, 285, 285),       # exit
    (1144, 68, 246, 244),                         # trap
)

# Display sizes at the default 40-pixel tile size.
OBJECT_SIZES = (
    (40, 26), (40, 26), (29, 40), (29, 40),
    (26, 12), (26, 12), (26, 12),
    (32, 28), (32, 28), (35, 35), (35, 35), (30, 30),
)

FIXTURE_REGIONS = ((181, 180, 356, 365), (907, 180, 358, 365), (1636, 179, 357, 366))
LANDMARK_REGIONS = (
    (130, 543, 263, 459), (554, 564, 433, 394), (1162, 543, 232, 462),
    (38, 112, 447, 278), (546, 88, 437, 333), (1100, 65, 366, 364),
)
LANDMARK_HEIGHTS = (62, 52, 67, 38, 39, 45)
WALL_LANDMARKS = {
    1: ((9, 4, 0), (10, 8, 3), (23, 15, 1), (22, 19, 2)),
    2: ((21, 4, 1), (6, 17, 0)),
    3: ((7, 2, 0), (18, 4, 2), (3, 15, 1), (26, 16, 5)),
    4: ((6, 13, 3), (14, 13, 1), (24, 3, 2)),
    5: ((5, 5, 0), (13, 12, 1), (21, 5, 3), (29, 11, 4)),
    6: ((6, 5, 0), (15, 15, 1), (23, 6, 3), (32, 5, 2)),
}


def draw_lab_object(
    atlas: pico2d.Image, index: int, x: float, y: float, tile_size: int
) -> None:
    width, height = OBJECT_SIZES[index]
    scale = tile_size / 40
    if index == 3:
        # The vertical wall crosses an east-west route. Its open gate
        # leaves just the north and south jambs inside the tile.
        left, bottom, source_width, source_height = OBJECT_REGIONS[index]
        atlas.clip_draw(left, bottom, source_width, 48,
                        x, y - 16 * scale, width * scale, 8 * scale)
        atlas.clip_draw(left, bottom + source_height - 64, source_width, 64,
                        x, y + 15 * scale, width * scale, 10 * scale)
        return
    lift = 2 if index == 5 else 0
    atlas.clip_draw(
        *OBJECT_REGIONS[index], x, y + lift * scale, width * scale, height * scale
    )


def draw_lab_fixture(atlas: pico2d.Image, index: int, x: float, y: float, tile_size: int) -> None:
    panel_size = tile_size * 0.82
    atlas.clip_draw(*FIXTURE_REGIONS[index], x, y, panel_size, panel_size)


def draw_lab_landmark(atlas: pico2d.Image, index: int, x: float, y: float, tile_size: int) -> None:
    region = LANDMARK_REGIONS[index]
    height = LANDMARK_HEIGHTS[index] * tile_size / 40
    atlas.clip_draw(*region, x, y + height / 2, height * region[2] / region[3], height)
