"""SDL textures for stationary and animated lighting."""

from __future__ import annotations

import ctypes

import pico2d
import pico2d.pico2d as sdl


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
