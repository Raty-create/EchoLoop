"""One rotating blade shape shared by the coolant-room fan and its shadow."""

from __future__ import annotations

from ctypes import c_int
from math import cos, sin, tau
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from shadow_shapes import PlanarShadow, Polygon
from systems.collision import centered_bounds


ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_vent_fan.png"
HOUSING_REGION = (193, 181, 867, 893)
COOLANT_FAN_MOUNTS = frozenset(((8, 3), (28, 5)))
BLADES = ((1.4, -0.8), (7.5, -3.1), (10.0, 0.1), (3.5, 2.2))
QUAD_INDICES = (c_int * 6)(0, 1, 2, 0, 2, 3)


def fan_angle(elapsed: float, phase: float) -> float:
    return (int(elapsed * 24) / 24 * tau / 3.6 + phase) % tau


def blade_polygons(x: float, y: float, scale: float, angle: float) -> tuple[Polygon, ...]:
    blades = []
    for blade in range(3):
        theta = angle + blade * tau / 3
        c, s = cos(theta) * scale, sin(theta) * scale
        blades.append(tuple((x + px * c - py * s, y + px * s + py * c) for px, py in BLADES))
    return tuple(blades)


def rotating_fan_shadow(x: float, light_y: float, scale: float, angle: float) -> PlanarShadow:
    y = light_y - 18 * scale
    outlines = blade_polygons(x, y, scale, angle)
    bounds = centered_bounds(x, y, 11 * scale, 11 * scale)
    return PlanarShadow(outlines, bounds, 40 * scale)


class VentFan:
    def __init__(self) -> None:
        self._housing: pico2d.Image | None = None

    def draw_housing(self, x: float, y: float, scale: float) -> None:
        if self._housing is None:
            self._housing = pico2d.load_image(str(ATLAS_PATH))
        self._housing.clip_draw(*HOUSING_REGION, x, y, 28 * scale, 28 * scale)

    def draw_blades(self, x: float, y: float, scale: float, angle: float) -> None:
        for polygon in blade_polygons(x, y, scale * 0.88, angle):
            tint = sdl.SDL_Color(103, 145, 147, 255)
            vertices = (sdl.SDL_Vertex * 4)(
                *(sdl.SDL_Vertex(sdl.SDL_FPoint(px, sdl.canvas_height - py), tint, sdl.SDL_FPoint())
                  for px, py in polygon)
            )
            sdl.SDL_RenderGeometry(sdl.renderer, None, vertices, 4, QUAD_INDICES, 6)
        pico2d.draw_rectangle(x - 2 * scale, y - 2 * scale, x + 2 * scale, y + 2 * scale,
                              43, 67, 73, filled=True)
        pico2d.draw_rectangle(x - scale, y, x + scale, y + scale, 125, 160, 155, filled=True)
