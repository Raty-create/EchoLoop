"""Render a hinged steel door with a textured leaf and fixed jambs."""

from __future__ import annotations

from ctypes import c_int
from math import cos, pi, sin
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from lab_depth import LabDepthRoom, LabModel
from perspective import PerspectiveView
from surface_geometry import draw_surface
from switch_art import SwitchMark, draw_switch_mark
from world_layer import WorldLayer


Point = tuple[float, float]
Region = tuple[int, int, int, int]
Color = tuple[int, int, int]
QUAD_INDICES = (c_int * 6)(0, 1, 2, 0, 2, 3)
DOOR_LEAF_LENGTH = 36


def door_leaf_pose(
    x: float, y: float, scale: float, horizontal: bool, open_fraction: float,
) -> tuple[float, float, float, float]:
    """Return the hinge position and ground-plane vector to the free end."""
    if horizontal:
        hinge_x, hinge_y, axis = x - 18 * scale, y - 2 * scale, 0.0
    else:
        hinge_x, hinge_y, axis = x, y + 18 * scale, -pi / 2
    turn = open_fraction * open_fraction * (3 - 2 * open_fraction)
    angle = axis + turn * pi / 2
    length = DOOR_LEAF_LENGTH * scale
    return hinge_x, hinge_y, length * cos(angle), length * sin(angle)


class DoorArt:
    ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_hinged_doors.png"
    FRONT: Region = (25, 748, 581, 337)
    BACK: Region = (648, 748, 581, 337)
    TOP_TRIM: Region = (33, 1044, 565, 32)
    EDGE_TRIM: Region = (574, 758, 23, 315)
    JAMB: Region = (231, 37, 166, 564)
    STRIKE: Region = (335, 42, 60, 547)
    THRESHOLD: Region = (648, 288, 584, 62)
    CLOSED_LIGHT = (241, 161, 81)
    OPEN_LIGHT = (135, 241, 191)
    LEAF_LENGTH = DOOR_LEAF_LENGTH
    LEAF_HEIGHT = 39
    # Shear the leaf projection slightly so edge-on poses still read.
    VIEW_SHEAR = 0.23

    def __init__(self, tile_size: int) -> None:
        self._atlas = pico2d.load_image(str(self.ATLAS_PATH))
        self._scale = tile_size / 40

    def draw(
        self, x: float, y: float, world_y: float, *, horizontal: bool,
        open_fraction: float, layer: WorldLayer | None, switch_mark: SwitchMark | None = None,
        view: PerspectiveView | None = None,
    ) -> None:
        s = self._scale
        foreground = layer if layer is not None else WorldLayer()
        color = self.OPEN_LIGHT if open_fraction == 1.0 else self.CLOSED_LIGHT
        hinge_x, hinge_y, dx, dy = door_leaf_pose(x, y, s, horizontal, open_fraction)
        hinge_depth = world_y + hinge_y - y
        if horizontal:
            latch_x, latch_y, latch_depth = x + 18 * s, hinge_y, hinge_depth
            axis = 0.0
        else:
            latch_x, latch_y, latch_depth = x, y - 18 * s, world_y - 18 * s
            axis = -pi / 2

        self._atlas.clip_composite_draw(
            *self.THRESHOLD, axis, "none", x, y, 40 * s, 6 * s,
        )
        leaf = (hinge_x, hinge_y, dx, dy)
        if view is not None:
            leaf = (*leaf, view)
        foreground.add(hinge_depth + min(0.0, dy), self._draw_leaf, *leaf)
        if view is None:
            foreground.add(hinge_depth - s, self._draw_jamb, hinge_x, hinge_y, color, switch_mark)
            foreground.add(latch_depth - s, self._draw_strike, latch_x, latch_y)
        else:
            foreground.add(hinge_depth - s, self._draw_raised_post,
                           hinge_x, hinge_y, view, 5, self.JAMB, color, switch_mark)
            foreground.add(latch_depth - s, self._draw_raised_post,
                           latch_x, latch_y, view, 3, self.STRIKE)
        if layer is None:
            foreground.draw()

    def _draw_leaf(
        self, x: float, y: float, dx: float, dy: float, view: PerspectiveView | None = None,
    ) -> None:
        # Build a thick panel from a face, its metal top, and the exposed edge.
        half_thickness = 4.2 / self.LEAF_LENGTH
        nx, ny = -dy * half_thickness, dx * half_thickness
        lift = 23 * self._scale
        shear = self.VIEW_SHEAR
        back_visible = dx - dy * shear < 0
        if view is not None:
            eye_x, eye_y = view.eye_on_plane
            back_visible = (eye_x - x) * nx + (eye_y - y) * ny > 0
        if back_visible:
            nx, ny = -nx, -ny

        def project(px: float, py: float, top: bool = False) -> Point:
            if view is not None:
                return view.raised_point(x + px, y + py, self.LEAF_HEIGHT * self._scale if top else 0)
            return x + px - py * shear, y + py + (lift if top else 0)

        hinge_front = project(-nx, -ny)
        tip_front = project(dx - nx, dy - ny)
        hinge_back = project(nx, ny)
        tip_back = project(dx + nx, dy + ny)
        top_hinge = project(-nx, -ny, True)
        top_tip = project(dx - nx, dy - ny, True)
        top_hinge_back = project(nx, ny, True)
        top_tip_back = project(dx + nx, dy + ny, True)
        self._draw_quad((top_hinge, top_tip, top_tip_back, top_hinge_back), (255, 255, 255),
                        self.TOP_TRIM)
        self._draw_quad((tip_front, tip_back, top_tip_back, top_tip), (161, 183, 190),
                        self.EDGE_TRIM)
        face = (hinge_front, tip_front, top_tip, top_hinge)
        self._draw_quad(face, (205, 219, 222) if back_visible else (255, 255, 255),
                        self.BACK if back_visible else self.FRONT, back_visible)

    def _draw_quad(
        self, points: tuple[Point, Point, Point, Point], color: Color,
        region: Region, flip: bool = False,
    ) -> None:
        left, bottom, width, height = region
        u0, u1 = (left + 0.5) / self._atlas.w, (left + width - 0.5) / self._atlas.w
        v0 = (self._atlas.h - bottom - height + 0.5) / self._atlas.h
        v1 = (self._atlas.h - bottom - 0.5) / self._atlas.h
        if flip:
            u0, u1 = u1, u0
        uv = ((u0, v1), (u1, v1), (u1, v0), (u0, v0))
        tint = sdl.SDL_Color(*color, 255)
        vertices = (sdl.SDL_Vertex * 4)(
            *(sdl.SDL_Vertex(sdl.SDL_FPoint(x, sdl.canvas_height - y),
                             tint, sdl.SDL_FPoint(u, v)) for (x, y), (u, v) in zip(points, uv))
        )
        sdl.SDL_RenderGeometry(sdl.renderer, self._atlas.texture, vertices, 4, QUAD_INDICES, 6)

    def _draw_jamb(self, x: float, y: float, color: Color, switch_mark: SwitchMark | None) -> None:
        s = self._scale
        self._atlas.clip_draw(*self.JAMB, x, y + 14 * s, 10 * s, 28 * s)
        if switch_mark is None:
            pico2d.draw_rectangle(
                x - 2 * s, y + 21 * s, x + 2 * s, y + 23 * s, *color, filled=True,
            )
        else:
            draw_switch_mark(x, y + 22 * s, s, switch_mark, color == self.OPEN_LIGHT)

    def _draw_strike(self, x: float, y: float) -> None:
        s = self._scale
        self._atlas.clip_draw(*self.STRIKE, x, y + 12 * s, 6 * s, 24 * s)

    def _draw_raised_post(
        self, x: float, y: float, view: PerspectiveView, half: float,
        region: Region, color: Color | None = None, switch_mark: SwitchMark | None = None,
    ) -> None:
        model = LabModel(x, y, self._scale, view)
        height = (self.LEAF_HEIGHT + 2) / LabDepthRoom.Z_SCALE
        model.block(-half, -half, half, half, 0, height,
                    (132, 155, 157), (77, 98, 104), (96, 114, 117))
        front = model.front_face(-half + 1, half - 1, 1, height - 2, -half)
        draw_surface(front, (221, 230, 231), image=self._atlas, region=region)
        if switch_mark is not None:
            px, py = model.point(0, -half, height - 2)
            draw_switch_mark(px, py, self._scale, switch_mark, color == self.OPEN_LIGHT)
        elif color is not None:
            model.panel(-2, 2, height - 4, height - 2, -half, color)
