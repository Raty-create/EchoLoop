"""Raised equipment and moving parts for the motion-puzzle stages."""

from collections.abc import Callable
from dataclasses import dataclass
from math import cos, sin, tau

from lab_depth import LabModel
from surface_geometry import Color, Point, draw_surface
from systems.collision import AABB

DEVICE_TILE_SIZE = 40


@dataclass(frozen=True)
class DeviceModel:
    footprint: AABB
    top_height: float
    base_height: float
    base_colors: tuple[Color, Color, Color]
    draw_body: Callable[[LabModel, float], None]


def _inspection_conveyor(model: LabModel, pose: float) -> None:
    block = model.block
    block(-18, -10, 18, 10, 7, 8, (33, 50, 53), (31, 48, 50), (36, 58, 59))
    for x in (-15, -9, -3, 3, 9, 15):
        block(x - 1.6, -9, x + 1.6, 9, 8, 10, (154, 171, 153), (86, 116, 108), (106, 143, 129))
    x = -13 + 26 * pose
    block(x - 3, -10, x + 3, 10, 10, 15, (179, 216, 109), (100, 135, 71), (130, 165, 82))
    block(x - 2, -7, x + 2, 7, 15, 16, (231, 236, 162), (108, 168, 109), (155, 193, 116))


def _archive_carriage(model: LabModel, pose: float) -> None:
    block = model.block
    for y in (-8, 7):
        block(-18, y, 18, y + 2, 4, 6, (189, 153, 91), (119, 89, 55), (126, 97, 59))
    x = -8 + 16 * pose
    block(x - 10, -9, x + 10, 10, 6, 22, (124, 96, 107), (81, 55, 71), (101, 72, 88))
    block(x - 11, -10, x + 11, 11, 22, 25, (178, 143, 113), (112, 86, 77), (134, 107, 89))
    block(x - 7, -6, x + 7, 7, 25, 26, (116, 91, 102), (110, 79, 87), (108, 81, 89))
    block(x - 6, -2, x + 6, 2, 26, 27, (227, 187, 120), (147, 111, 72), (181, 141, 91))
    for low in (8, 15):
        model.panel(x - 8, x + 8, low, low + 6, -9.1, (146, 111, 113))
        model.panel(x - 4, x + 4, low + 2, low + 4, -9.2, (235, 198, 127))


def _shutter_control(model: LabModel, pose: float) -> None:
    block, panel = model.block, model.panel
    block(-10, -8, 10, 8, 5, 29, (163, 85, 65), (121, 49, 43), (147, 66, 53))
    block(-12, -10, 12, 10, 29, 33, (221, 141, 95), (157, 68, 49), (176, 95, 62))
    block(-8, -5, 8, 5, 33, 34, (96, 53, 50), (101, 57, 49), (122, 66, 50))
    for x in (-5, 1):
        draw_surface((model.point(x, -5, 34.1), model.point(x + 2, -5, 34.1),
                      model.point(x + 6, 5, 34.1), model.point(x + 4, 5, 34.1)), (249, 183, 91))
    panel(-7, 7, 9, 27, -8.1, (63, 48, 49))
    for low in (12, 17, 22):
        panel(-5, 1, low, low + 1.5, -8.2, (149, 112, 93))
    height = 10 + 13 * pose
    panel(3, 6, height, height + 3, -8.2, (255, 205, 102))


def _lift_control(model: LabModel, pose: float) -> None:
    block = model.block
    block(-8, -7, 8, 8, 5, 6, (31, 47, 67), (36, 51, 68), (40, 60, 80))
    for x in model.farthest_first((-11, 11)):
        block(x - 3, -4, x + 3, 8, 5, 32, (131, 170, 199), (60, 104, 140), (80, 123, 163))
    block(-13, -3, 13, 7, 31, 36, (154, 190, 212), (75, 118, 153), (93, 140, 174))
    block(-1, 1, 1, 3, 5, 31, (132, 165, 182), (79, 112, 131), (104, 133, 151))
    z = 6 + 15 * pose
    block(-8, -5, 8, 6, z, z + 4, (237, 191, 99), (189, 135, 72), (213, 163, 91))
    model.panel(-5, 5, z + 1, z + 2, -5.1, (255, 215, 125))


def _reciprocating_pump(model: LabModel, pose: float) -> None:
    block, panel = model.block, model.panel
    z = 18 + 12 * pose
    block(-3, -7, 3, 7, 13, z, (208, 237, 230), (131, 177, 180), (167, 213, 212))
    block(-10, -9, 10, 9, 5, 17, (133, 184, 179), (58, 115, 117), (83, 145, 145))
    panel(-7, 7, 8, 13, -9.1, (30, 77, 84))
    panel(-5, 5, 9, 11, -9.2, (107, 212, 193))
    block(-13, -10, 13, 10, z, z + 6, (182, 217, 198), (96, 155, 146), (128, 182, 167))
    block(-7, -6, 7, 6, z + 6, z + 8, (111, 157, 151), (62, 102, 105), (82, 131, 130))
    block(-4, -3, 4, 3, z + 8, z + 11, (203, 221, 197), (119, 155, 143), (156, 182, 162))


def _drain_valve(model: LabModel, pose: float) -> None:
    block, point = model.block, model.point
    block(-18, -4, 18, 5, 5, 13, (188, 151, 100), (116, 81, 54), (147, 108, 69))
    for x in (-13, 13):
        block(x - 2, -6, x + 2, 7, 4, 15, (208, 178, 128), (135, 104, 74), (166, 134, 91))
    block(-4, -3, 4, 4, 12, 23, (183, 161, 110), (117, 92, 57), (148, 124, 77))

    def rim(radius: float, angle: float) -> Point:
        return point(radius * cos(angle), radius * sin(angle), 23)

    rotation = pose * tau / 3
    for segment in range(12):
        a, b = rotation + segment * tau / 12, rotation + (segment + 1) * tau / 12
        color = (250, 198, 115) if segment == 0 else (187, 100, 60)
        draw_surface((rim(12, a), rim(12, b), rim(8, b), rim(8, a)), color)
    for spoke in range(3):
        angle = rotation + spoke * tau / 3
        draw_surface((rim(9, angle - 0.13), rim(9, angle + 0.13),
                      rim(2, angle + 0.40), rim(2, angle - 0.40)), (210, 133, 76))


def _spare_socket(model: LabModel, pose: float) -> None:
    block = model.block
    for x in model.farthest_first((-10, 10)):
        block(x - 3, -5, x + 3, 8, 6, 12, (156, 137, 181), (91, 76, 126), (119, 100, 147))
    block(-6, 2, 6, 7, 6, 13, (172, 149, 198), (96, 79, 130), (125, 102, 154))
    x = -6 + 12 * pose
    block(x - 1, -4, x + 1, 1, 6, 7, (192, 176, 224), (105, 84, 142), (137, 116, 176))


DEVICE_MODELS = {
    "inspection_conveyor": DeviceModel(
        (-19, 19, -12, 12), 16, 7, ((86, 114, 106), (39, 62, 63), (53, 77, 75)), _inspection_conveyor,
    ),
    "archive_carriage": DeviceModel(
        (-19, 19, -12, 12), 27, 4, ((81, 66, 77), (54, 43, 55), (67, 54, 66)), _archive_carriage,
    ),
    "fire_shutter": DeviceModel(
        (-13, 13, -12, 10), 34, 5, ((112, 81, 60), (68, 47, 40), (86, 60, 48)), _shutter_control,
    ),
    "freight_lift": DeviceModel(
        (-15, 15, -12, 12), 36, 5, ((94, 117, 137), (50, 70, 89), (68, 91, 115)), _lift_control,
    ),
    "reciprocating_pump": DeviceModel(
        (-15, 15, -12, 12), 41, 5, ((101, 123, 125), (53, 84, 89), (67, 102, 108)), _reciprocating_pump,
    ),
    "drain_valve": DeviceModel(
        (-17, 17, -12, 10), 23, 4, ((107, 106, 85), (66, 71, 64), (84, 91, 77)), _drain_valve,
    ),
    "spare_socket": DeviceModel(
        (-15, 15, -12, 10), 13, 6, ((96, 87, 117), (55, 48, 75), (71, 63, 92)), _spare_socket,
    ),
}


def motion_device_bounds(art: str, center: Point, tile_size: int) -> AABB:
    x, y = center
    scale = tile_size / DEVICE_TILE_SIZE
    left, right, front, back = DEVICE_MODELS[art].footprint
    return x + left * scale, x + right * scale, y + front * scale, y + back * scale


def motion_device_prompt_point(model: LabModel, art: str) -> Point:
    device = DEVICE_MODELS[art]
    # Reserve space for the highest point of any moving part.
    x, y = model.point(0, device.footprint[3], device.top_height)
    return model.view.project_plane(x, y) if model.view is not None else (x, y)


def draw_motion_device(model: LabModel, art: str, pose: float, connected: bool) -> None:
    device = DEVICE_MODELS[art]
    left, right, front, back = device.footprint
    model.block(left, front, right, back, 0, device.base_height, *device.base_colors)
    device.draw_body(model, pose)
    # Each machine has the same cartridge slot, with a seated cartridge only when connected.
    model.panel(-7, 7, 0.5, 3.5, front - 0.1, (28, 34, 42))
    if connected:
        model.panel(-5, 5, 1, 3, front - 0.2, (156, 233, 199))
    else:
        model.panel(-5, -3, 1, 3, front - 0.2, (216, 154, 86))


def draw_transfer_deck(model: LabModel, width: float, depth: float, extension: float, art: str) -> None:
    block = model.block
    x, y = width / 2, depth / 2
    archive = art == "archive_carriage"
    rail = (183, 148, 93) if archive else (131, 164, 155)
    tread = (138, 107, 109) if archive else (121, 151, 141)
    cleat = (207, 170, 108) if archive else (171, 194, 161)
    block(-x, -y, x, y, -1, 0, (25, 34, 44), (25, 34, 44), (25, 34, 44))
    for edge in (-y, y - 2):
        block(-x, edge, x, edge + 2, 0, 1, rail, (63, 67, 68), (76, 79, 77))
    if extension <= 0:
        return
    end = -x + width * extension
    block(-x, -y + 2, end, y - 2, 0, 1, tread, (66, 75, 76), (76, 86, 86))
    if archive:
        for row in (-y + 6, y - 8):
            block(-x, row, end, row + 2, 1, 2, cleat, (93, 72, 58), rail)
    else:
        for column in range(4, int(width * extension) - 1, 6):
            block(-x + column, -y + 3, -x + column + 1, y - 3, 1, 2, cleat,
                  (83, 109, 102), rail)


def draw_fire_shutter(model: LabModel, depth: float, opening: float) -> None:
    block, point = model.block, model.point
    edge = depth / 2
    housing = 36
    trim = (236, 174, 91)
    frame = (158, 77, 58), (113, 52, 48), (128, 61, 50)
    block(-8, edge - 4, 8, edge, 0, housing, *frame)
    if opening < 1:
        bottom = housing * opening
        block(-7, -edge + 4, 7, edge - 4, bottom, housing,
              (171, 148, 133), (144, 136, 126), (124, 114, 111))
        side = 7.1 if model.view is not None and model.view.eye_on_plane[0] > model.x else -7.1
        for rib in range(4, int(housing - bottom) - 1, 5):
            z = bottom + rib
            draw_surface((point(side, -edge + 4, z), point(side, edge - 4, z),
                          point(side, edge - 4, z + 2), point(side, -edge + 4, z + 2)),
                         (204, 175, 149))
        model.panel(-6, 6, bottom, min(bottom + 2, housing), -edge + 3.9, trim)
    # The leading post is split so the shutter's low edge remains visible end-on.
    block(-9, -edge, -6, -edge + 4, 0, housing, *frame)
    block(6, -edge, 9, -edge + 4, 0, housing, *frame)
    block(-10, -edge, 10, edge, housing, housing + 8,
          (201, 107, 73), (150, 62, 48), (169, 76, 54))
    cap = housing + 8
    block(-6, -edge + 4, 6, edge - 4, cap, cap + 1,
          (62, 54, 52), (102, 60, 51), (111, 67, 52))
    for y in range(round(-edge + 5), round(edge - 4), 5):
        filled = y + edge - 5 < (depth - 8) * opening
        color = (201, 176, 150) if filled else (106, 82, 73)
        block(-5, y, 5, y + 2, cap + 1, cap + 1.5, color, (93, 73, 65), (112, 91, 77))
    model.panel(-5, 5, cap - 4, cap - 2, -edge - 0.1,
                (123, 229, 179) if opening == 1 else trim)


def draw_shutter_threshold(model: LabModel, depth: float, passable: bool) -> None:
    edge = depth / 2
    light = (119, 217, 177) if passable else (245, 152, 83)
    for x in (-16, 10):
        model.block(x, -edge + 2, x + 6, edge - 2, 0, 1,
                    (58, 54, 48), (40, 40, 43), (46, 46, 49))
        for y in range(round(-edge + 4), round(edge - 4), 6):
            model.block(x + 2, y, x + 4, y + 3, 1, 1.2, light, (91, 73, 65), (89, 79, 69))
