"""SDL textures for stationary and animated lighting."""

from __future__ import annotations

import ctypes
import math
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

if TYPE_CHECKING:
    from camera import Camera


def make_light_texture(width: int, height: int, pixels: ctypes.Array, blend_mode: int) -> pico2d.Image:
    texture = sdl.SDL_CreateTexture(
        sdl.renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_STATIC, width, height,
    )
    if not texture:
        raise RuntimeError("Unable to create a light texture.")
    if (
        sdl.SDL_UpdateTexture(texture, None, pixels, width * 4) != 0
        or sdl.SDL_SetTextureBlendMode(texture, blend_mode) != 0
        or sdl.SDL_SetTextureScaleMode(texture, sdl.SDL_ScaleModeLinear) != 0
    ):
        sdl.SDL_DestroyTexture(texture)
        raise RuntimeError("Unable to configure a light texture.")
    return pico2d.Image(texture)


def draw_world_texture(image: pico2d.Image, camera: Camera, width: int, height: int) -> None:
    """Scale only the visible part of a map-sized light or fog texture."""
    x, world_bottom = camera.world_to_screen(0, 0)
    y = sdl.canvas_height - world_bottom - height
    scale_x, scale_y = width / image.w, height / image.h
    # Keep one source texel outside the viewport for bilinear filtering. The
    # destination uses the original world transform, including fractional edges.
    left = max(0, math.floor(-x / scale_x) - 1)
    top = max(0, math.floor((camera.top_inset - y) / scale_y) - 1)
    right = min(image.w, math.ceil((camera.viewport_width - x) / scale_x) + 1)
    bottom = min(image.h, math.ceil((camera.viewport_height - y) / scale_y) + 1)
    if left >= right or top >= bottom:
        return
    source = sdl.SDL_Rect(left, top, right - left, bottom - top)
    dest = sdl.SDL_FRect(x + left * scale_x, y + top * scale_y,
                         source.w * scale_x, source.h * scale_y)
    sdl.SDL_RenderCopyF(sdl.renderer, image.texture, source, dest)


def soft_glow_texture(falloff: float = 3) -> pico2d.Image:
    size = 32
    pixels = (ctypes.c_ubyte * (size * size * 4))()
    center = (size - 1) / 2
    for row in range(size):
        for column in range(size):
            distance = ((column - center) / center) ** 2 + ((row - center) / center) ** 2
            opacity = round(255 * max(0, 1 - distance) ** falloff)
            offset = (row * size + column) * 4
            pixels[offset:offset + 4] = (255, 255, 255, opacity)
    return make_light_texture(size, size, pixels, sdl.SDL_BLENDMODE_ADD)
