"""One rotating blade shape shared by the coolant-room fan and its shadow."""

from __future__ import annotations

from ctypes import c_int
from math import cos, sin, tau
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from lab_depth import LabModel
from perspective import PerspectiveView
from shadow_shapes import PlanarShadow, Polygon
from surface_geometry import draw_surface
from systems.collision import centered_bounds


ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_vent_fan.png"
HOUSING_REGION = (193, 181, 867, 893)
COOLANT_FAN_MOUNTS = frozenset(((8, 3), (28, 5)))
BLADES = ((1.4, -0.8), (7.5, -3.1), (10.0, 0.1), (3.5, 2.2))
QUAD_INDICES = (c_int * 6)(0, 1, 2, 0, 2, 3)
RIM_POINTS = tuple((cos(i * tau / 12), sin(i * tau / 12)) for i in range(12))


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
    HUB_HEIGHT = 20
    BLADE_DEPTH = -14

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

    def draw_raised(self, x: float, y: float, scale: float, angle: float, view: PerspectiveView) -> None:
        """Build the wall bracket, recessed rotor, and bevel around the air intake."""
        model = LabModel(x, y, scale, view)
        model.block(-15, -3, 15, 0, 6, 34, (105, 132, 133), (52, 76, 84), (65, 92, 95))
        depth = self.BLADE_DEPTH
        model.block(-14, depth, 14, -3, 7, 33, (132, 155, 152), (77, 103, 109), (54, 81, 89))
        center = self.HUB_HEIGHT

        def ring(radius: float, depth: float):
            return tuple(model.point(px * radius, depth, center + pz * radius)
                         for px, pz in RIM_POINTS)

        opening = ring(10.9, depth)
        face_center = model.point(0, depth, center)
        for a, b in zip(opening, opening[1:] + opening[:1]):
            draw_surface((face_center, a, b, b), (16, 31, 41))

        for blade in blade_polygons(0, center, 0.95, angle):
            front = tuple(model.point(px, depth - 1, height) for px, height in blade)
            back = tuple(model.point(px, depth, height) for px, height in blade)
            draw_surface((back[1], back[2], front[2], front[1]), (67, 102, 110))
            draw_surface(front, (147, 192, 191))

        model.block(-2.2, depth - 2, 2.2, depth + 1, center - 2.3, center + 2.3,
                    (163, 186, 178), (84, 115, 120), (64, 92, 95))
        inside, outside = ring(10.7, depth - 2), ring(12.6, depth - 3)
        for index, outer in enumerate(outside):
            following = (index + 1) % len(outside)
            draw_surface((inside[index], inside[following], opening[following], opening[index]),
                         (44, 72, 81))
            tint = (156, 184, 177) if RIM_POINTS[index][1] >= 0 else (73, 105, 109)
            draw_surface((outer, outside[following], inside[following], inside[index]), tint)

        for screw in (-12, 10):
            model.panel(screw, screw + 2, 9, 11, depth, (183, 196, 183))
            model.panel(screw, screw + 2, 29, 31, depth, (183, 196, 183))
