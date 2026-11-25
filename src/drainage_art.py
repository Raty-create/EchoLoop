"""World props and the optical readout for the drainage laboratory."""

from __future__ import annotations

from collections.abc import Callable
from math import sin
from typing import TYPE_CHECKING

import pico2d

from lab_depth import LabDepthRoom, LabModel
from perspective import PerspectiveView
from surface_geometry import Color, Point, draw_surface

if TYPE_CHECKING:
    from camera import Camera
    from stages.drainage import DrainageStage, Point3, Socket
    from world_layer import WorldLayer


STEEL = (90, 111, 120)
AMBER = (218, 155, 75)
PUMP = (78, 198, 231)
LIFT = (139, 218, 121)
SHAFT = (238, 212, 154)
PORTS = (PUMP, LIFT)


def _housing(block, kind: str, height: float, active: bool) -> None:
    """Share the same equipment silhouettes between both camera views."""
    def part(x0, y0, x1, y1, z0, z1, color):
        face = tuple(round(channel * 0.70) for channel in color)
        side = tuple(round(channel * 0.49) for channel in color)
        block(x0, y0, x1, y1, z0, z1, color, face, side)

    if kind == "lift":
        for x in (-23, 17):
            part(x, -12, x + 6, -5, 0, 75, STEEL)
        part(-24, -14, 24, 19, height, height + 5, LIFT if active else STEEL)
        part(-19, -10, 19, 15, height + 5, height + 6, (50, 79, 73))
        for x in (-21, 16):
            part(x, 13, x + 5, 17, height + 5, height + 6, AMBER)
    elif kind == "motor":
        part(-27, -22, 27, 22, 0, 6, STEEL)
        part(-22, -18, 22, 18, 6, 72, (177, 129, 81))
        for x in (-20, -10, 0, 10):
            part(x, -20, x + 4, 20, 8, 74, AMBER)
        part(-14, -11, 14, 11, 74, height, AMBER if active else SHAFT)
    elif kind == "pump":
        part(-23, -17, 23, 17, 0, 4, STEEL)
        part(-18, -14, 18, 14, 4, height, (57, 115, 137))
        part(-15, -13, -7, 11, height, height + 13, STEEL)
        part(-13, -4, 15, 7, height + 9, height + 13, STEEL)
        part(-4, -16, 14, -13, 11, 19, PUMP if active else (89, 128, 141))
    elif kind == "cart":
        part(-12, -9, 12, 9, 1, 8, STEEL)
        for x in (-9, 6):
            part(x, -8, x + 3, 8, 8, height - 6, (155, 119, 78))
        part(-15, -5, 15, 5, height - 6, height, SHAFT)
    else:
        part(-12, -9, 12, 9, 0, 4, STEEL)
        part(-8, -6, 8, 6, 4, 27, (46, 84, 93))
        part(-12, -7, 12, 9, 27, 32, PUMP)


def _devices(stage: DrainageStage):
    pump, lift = stage.targets
    return (
        (stage.motor, "motor", stage.motor.height, stage.connection is not None),
        (pump, "pump", pump.height, stage.drain_time is not None and not stage.drained),
        (lift, "lift", stage.lift_height, stage.exit_unlocked or stage.connection == 1),
        (stage.cart, "cart", stage.cart.height, stage.connection is not None),
    )


def _deck(x0: float, x1: float, y0: float, y1: float) -> tuple[Point, Point, Point, Point]:
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


def _floor(stage: DrainageStage, surface: Callable, *, detailed: bool) -> None:
    for column, row in stage.water_tiles:
        x, y = stage.tile_map.position_for_tile((column, row))
        surface(_deck(x - 20, x + 20, y - 20, y + 20), (27, 43, 49))
        if not stage.drained:
            breadth = 18 * (1 - stage.drain_progress)
            surface(_deck(x - 19, x + 19, y - breadth, y + breadth), (25, 101, 121))
            if detailed:
                shine = round(15 * sin(stage.tile_map.environment_elapsed * 5 + column))
                surface(_deck(x - 15, x + 15, y - 1, y + 1), (49, 162 + shine, 181))
    x0, x1 = stage.docks[0] - 40, stage.docks[1] + 40
    segments = ((x0, x1),) if stage.drained else ((x0, stage.canal_x[0]), (stage.canal_x[1], x1))
    for edge in (-9, 9):
        y = stage.rail_y + edge
        for start, end in segments:
            surface(_deck(start, end, y - 2, y + 2), (82, 113, 122))
    for x, tint in zip(stage.docks, PORTS):
        y = stage.rail_y
        surface(_deck(x - 15, x + 15, y - 13, y + 13), (44, 57, 60))
        for offset in (-15, 13):
            surface(_deck(x + offset, x + offset + 2, y - 13, y + 13), tint)


def draw_room_equipment(stage: DrainageStage, camera: Camera | None, layer: WorldLayer | None) -> None:
    world_to_screen = camera.world_to_screen if camera else lambda x, y: (x, y)
    view = camera if isinstance(camera, PerspectiveView) else None
    _floor(stage, lambda points, color: draw_surface(tuple(world_to_screen(*p) for p in points), color),
           detailed=True)

    def draw(socket: Socket, kind: str, height: float, active: bool) -> None:
        model = LabModel(*world_to_screen(socket.x, socket.y), 1, view)
        z_scale = LabDepthRoom.Z_SCALE if view is not None else 1.0

        def block(x0, y0, x1, y1, z0, z1, color, face, side):
            model.block(x0, y0, x1, y1, z0 / z_scale, z1 / z_scale, color, face, side)

        _housing(block, kind, height, active)

    from stages.drainage import Socket
    for device in (*_devices(stage), (Socket(*stage.console, 0), "console", 0, stage.observing)):
        if layer is None:
            draw(*device)
        else:
            layer.add(device[0].y, draw, *device)


def draw_observation(stage: DrainageStage, width: int, height: int) -> None:
    """Draw projected machinery and the live optical alignment readout."""
    view = stage.observation
    x0, x1 = stage.targets[0].x - 60, stage.targets[1].x + 60
    y0, y1 = stage.targets[0].y - 55, stage.motor.y + 80
    bounds = [view.project((x, y, z)) for x, y in _deck(x0, x1, y0, y1) for z in (0, stage.motor.height)]
    sx0, sx1 = min(x for x, _ in bounds), max(x for x, _ in bounds)
    sy0, sy1 = min(y for _, y in bounds), max(y for _, y in bounds)
    focal = min(width * 0.75 / (sx1 - sx0), height * 0.65 / (sy1 - sy0))

    def point(x: float, y: float, z: float) -> Point:
        sx, sy = view.project((x, y, z))
        return width / 2 + (sx - (sx0 + sx1) / 2) * focal, height / 2 + (sy - (sy0 + sy1) / 2) * focal

    def plane(points, color):
        draw_surface(tuple(point(x, y, 0) for x, y in points), color)

    pico2d.draw_rectangle(0, 0, width, height, 12, 23, 34, filled=True)
    for x in range(round(x0), round(x1), 40):
        for y in range(round(y0), round(y1), 40):
            shade = (24, 42, 53) if (x + y) % 80 else (28, 48, 57)
            plane(_deck(x, x + 39, y, y + 39), shade)
    _floor(stage, plane, detailed=False)

    for socket, kind, device_height, active in sorted(
        _devices(stage), key=lambda device: (device[0].x - view.eye[0]) ** 2 + (device[0].y - view.eye[1]) ** 2,
        reverse=True,
    ):
        def block(x0, y0, x1, y1, z0, z1, color, face, side):
            x0, x1 = socket.x + x0, socket.x + x1
            y0, y1 = socket.y + y0, socket.y + y1
            near_x = x0 if view.eye[0] < socket.x else x1
            near_y = y0 if view.eye[1] < socket.y else y1
            draw_surface(tuple(point(near_x, y, z) for y, z in
                               ((y0, z0), (y1, z0), (y1, z1), (y0, z1))), side)
            draw_surface(tuple(point(x, near_y, z) for x, z in
                               ((x0, z0), (x1, z0), (x1, z1), (x0, z1))), face)
            draw_surface(tuple(point(x, y, z1) for x, y in _deck(x0, x1, y0, y1)), color)

        _housing(block, kind, device_height, active)

    def reticle(center: Point, radius: int, color: Color) -> None:
        x, y = center
        pico2d.draw_rectangle(x - radius, y - radius, x + radius, y + radius, *color)
        pico2d.draw_line(x - radius - 3, y, x - radius + 3, y, *color)
        pico2d.draw_line(x + radius - 3, y, x + radius + 3, y, *color)

    motor = point(*stage.motor.point)
    for socket, radius, color in ((stage.motor, 15, AMBER), (stage.cart, 10, SHAFT),
                                   (stage.targets[stage.view_index], 20, PORTS[stage.view_index])):
        reticle(point(*socket.point), radius, color)
    if stage.aligned:
        reticle(motor, 25, (98, 255, 223))
