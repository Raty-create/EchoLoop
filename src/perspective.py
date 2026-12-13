"""A weak pinhole projection for the playfield."""

from __future__ import annotations

from collections.abc import Callable
from ctypes import byref, c_int
from math import ceil, cos, floor, radians, sin

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from surface_geometry import Color, Point, Region, draw_surface


class PerspectiveProjection:
    """Project a flat world and place elevated geometry on the same sight lines."""

    PITCH = radians(66)

    def __init__(self, width: int, height: int) -> None:
        self.center_x = width / 2
        self.center_y = height / 2
        self.distance = height * 2.2
        self._sin = sin(self.PITCH)
        self._cos = cos(self.PITCH)
        self._eye_y = self.center_y - self.distance * self._cos
        self._eye_z = self.distance * self._sin

    def project(self, x: float, y: float, height: float = 0) -> tuple[float, float]:
        dy = y - self.center_y
        scale = self.scale_at(y, height)
        return (
            self.center_x + (x - self.center_x) * scale,
            self.center_y + (dy * self._sin + height * self._cos) * scale,
        )

    def scale_at(self, y: float, height: float = 0) -> float:
        return self.distance / (
            self.distance + (y - self.center_y) * self._cos - height * self._sin
        )

    def unproject_ground(self, screen_x: float, screen_y: float) -> Point:
        offset_y = screen_y - self.center_y
        dy = offset_y / (self._sin - offset_y * self._cos / self.distance)
        ground_y = self.center_y + dy
        return self.center_x + (screen_x - self.center_x) / self.scale_at(ground_y), ground_y

    def ground_intersection(self, x: float, y: float, height: float) -> tuple[float, float]:
        """Intersect the eye-to-point ray with the ground rendering plane."""
        scale = self._eye_z / (self._eye_z - height)
        return (self.center_x + (x - self.center_x) * scale,
                self._eye_y + (y - self._eye_y) * scale)

    @property
    def ground_eye(self) -> Point:
        return self.center_x, self._eye_y


class PerspectiveView(Camera):
    """An expanded 2D view used to compose the world before projection."""

    PLAYER_SIDE_INSET = 0.28

    def __init__(self, camera: Camera, pad_x: int, pad_y: int, focus: Point | None = None) -> None:
        super().__init__(camera.viewport_width + 2 * pad_x, camera.playfield_height + 2 * pad_y,
                         camera.world_width, camera.world_height)
        self._pad_x, self._pad_y = pad_x, pad_y
        self.projection = PerspectiveProjection(camera.viewport_width, camera.playfield_height)
        screen_width, screen_height = camera.viewport_width, camera.playfield_height
        left, far = self.projection.unproject_ground(0, screen_height)
        _, near = self.projection.unproject_ground(0, 0)
        y = self._framed_origin(camera.y, -near, self.world_height - far)
        if focus is None:
            right, _ = self.projection.unproject_ground(screen_width, screen_height)
            x = self._framed_origin(camera.x, -left, self.world_width - right)
        else:
            x, y = self._frame_player(camera.tracked_x, y, focus, screen_width, screen_height)
        self.x, self.y = x - pad_x, y - pad_y

    def _frame_player(
        self, tracked_x: float, y: int, focus: Point, width: int, height: int,
    ) -> tuple[int, int]:
        focus_x, focus_y = focus
        _, near = self.projection.unproject_ground(width / 2, min(24, height / 4))
        _, far = self.projection.unproject_ground(width / 2, height - min(60, height / 4))
        y = self._framed_origin(y, focus_y - far, focus_y - near)
        scale = self.projection.scale_at(focus_y - y)
        # Use the same pan across the map, including where a world-bound
        # camera would stop. The player travels through the inner screen area.
        span = min(width * (1 - 2 * self.PLAYER_SIDE_INSET), self.world_width * scale * 0.9)
        screen_offset = (tracked_x / self.world_width - 0.5) * span
        origin = tracked_x - width / 2 - screen_offset / scale
        # Leave room for the sprite during an abrupt change in the tracked target.
        focus_half_width = (width / 2 - min(34, width / 4)) / scale
        center = focus_x - width / 2
        x = self._framed_origin(origin, center - focus_half_width, center + focus_half_width)
        return x, y

    @staticmethod
    def _framed_origin(position: float, minimum: float, maximum: float) -> int:
        start, end = ceil(minimum), floor(maximum)
        if start > end:
            return round((minimum + maximum) * 0.5)
        return max(start, min(end, round(position)))

    def raised_point(self, x: float, y: float, height: float) -> tuple[float, float]:
        plane_x, plane_y = self.projection.ground_intersection(x - self._pad_x, y - self._pad_y, height)
        return plane_x + self._pad_x, plane_y + self._pad_y

    def project_plane(self, x: float, y: float) -> Point:
        return self.projection.project(x - self._pad_x, y - self._pad_y)

    def scale_on_plane(self, y: float) -> float:
        return self.projection.scale_at(y - self._pad_y)

    @property
    def eye_on_plane(self) -> Point:
        x, y = self.projection.ground_eye
        return x + self._pad_x, y + self._pad_y

    def world_clip(self) -> sdl.SDL_Rect:
        left = max(0, -self.x)
        top = max(0, self.viewport_height - (self.world_height - self.y))
        right = min(self.viewport_width, self.world_width - self.x)
        bottom = min(self.viewport_height, self.viewport_height + self.y)
        return sdl.SDL_Rect(left, top, right - left, bottom - top)

    def draw_billboard(
        self, image: pico2d.Image, source: Region, ground: Point,
        destination: tuple[float, float, int, int],
        *, flip_horizontal: bool = False, tint: Color = (255, 255, 255), alpha: int = 255,
    ) -> None:
        """Keep a character upright and uniformly scaled around its ground pivot."""
        gx, gy = ground
        screen_x, screen_y = self.project_plane(gx, gy)
        scale = self.scale_on_plane(gy)
        x, y, width, height = destination
        left, right = x - width / 2, x + width / 2
        bottom, top = y - height / 2, y + height / 2
        points = []
        for px, py in ((left, bottom), (right, bottom), (right, top), (left, top)):
            plane_x, plane_y = self.projection.unproject_ground(
                screen_x + (px - gx) * scale, screen_y + (py - gy) * scale,
            )
            points.append((plane_x + self._pad_x, plane_y + self._pad_y))
        draw_surface(tuple(points), tint, alpha, image=image, region=source,
                     flip_horizontal=flip_horizontal)


class PerspectiveRenderer:
    """Warp the world, lighting, visibility and debug geometry in one pass."""

    STRIP_HEIGHT = 12
    CELL_WIDTH = 64
    TARGET_SCALE = 2

    def __init__(self) -> None:
        self._target = None
        self._mesh = None
        self._size = None
        self._target_scale = 1

    def close(self) -> None:
        if self._target:
            sdl.SDL_DestroyTexture(self._target)
        self._target = self._mesh = self._size = None

    def draw(
        self, camera: Camera, draw_world: Callable[[PerspectiveView], None], *,
        focus: Point, offset: tuple[int, int] = (0, 0),
    ) -> None:
        renderer = sdl.renderer
        if not sdl.SDL_RenderTargetSupported(renderer):
            raise RuntimeError("The 2.5D renderer requires SDL render targets.")
        pad_x = ceil(camera.viewport_width * 0.16)
        pad_y = ceil(camera.playfield_height * 0.20)
        view = PerspectiveView(camera, pad_x, pad_y, focus)
        # Render-only shake: slide the world inside the padded target.
        view.x += offset[0]
        view.y += offset[1]
        size = (view.viewport_width, view.viewport_height, sdl.canvas_height)
        if size != self._size:
            self.close()
            for scale in (self.TARGET_SCALE, 1):
                self._target = sdl.SDL_CreateTexture(
                    renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_TARGET,
                    size[0] * scale, size[1] * scale,
                )
                if self._target:
                    self._target_scale = scale
                    break
            if not self._target:
                raise RuntimeError("Unable to allocate the 2.5D render target.")
            sdl.SDL_SetTextureScaleMode(self._target, sdl.SDL_ScaleModeLinear)
            self._mesh = self._build_mesh(view, pad_x, pad_y)
            self._size = size

        original_width, original_height = sdl.canvas_width, sdl.canvas_height
        previous_target = sdl.SDL_GetRenderTarget(renderer)
        logical_width, logical_height = c_int(), c_int()
        sdl.SDL_RenderGetLogicalSize(renderer, byref(logical_width), byref(logical_height))
        if sdl.SDL_SetRenderTarget(renderer, self._target) != 0:
            raise RuntimeError("Unable to bind the 2.5D render target.")
        try:
            sdl.SDL_RenderSetLogicalSize(renderer, 0, 0)
            # Preserve sprite detail for the projection pass while the world
            # and clip rectangles continue to use logical coordinates.
            sdl.SDL_RenderSetScale(renderer, self._target_scale, self._target_scale)
            sdl.canvas_width, sdl.canvas_height = size[:2]
            draw_world(view)
        finally:
            sdl.canvas_width, sdl.canvas_height = original_width, original_height
            sdl.SDL_SetRenderTarget(renderer, previous_target)
            sdl.SDL_RenderSetLogicalSize(renderer, logical_width.value, logical_height.value)

        vertices, indices = self._mesh
        if sdl.SDL_RenderGeometry(renderer, self._target, vertices, len(vertices), indices, len(indices)) != 0:
            raise RuntimeError("Unable to composite the 2.5D playfield.")

    def _build_mesh(self, view: PerspectiveView, pad_x: int, pad_y: int):
        width, height = view.viewport_width, view.viewport_height
        tint = sdl.SDL_Color(255, 255, 255, 255)
        points, faces = [], []
        columns = (*range(0, width, self.CELL_WIDTH), width)
        stride = len(columns)
        # Keep affine interpolation local so long vertical hardware edges do
        # not bend at the diagonal of each perspective mesh cell.
        for row, y in enumerate((*range(0, height, self.STRIP_HEIGHT), height)):
            for column, x in enumerate(columns):
                sx, sy = view.projection.project(x - pad_x, y - pad_y)
                points.append(sdl.SDL_Vertex(sdl.SDL_FPoint(sx, sdl.canvas_height - sy), tint,
                                             sdl.SDL_FPoint(x / width, 1 - y / height)))
                if row and column:
                    a = (row - 1) * stride + column - 1
                    faces.extend((a, a + 1, a + stride + 1, a, a + stride + 1, a + stride))
        return (sdl.SDL_Vertex * len(points))(*points), (c_int * len(faces))(*faces)
