"""Static room lighting composited over the 2D world."""

from __future__ import annotations

import ctypes
import math
from collections.abc import Iterable

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from stages.tile_map import TileMap


# Ambient color and pools of light in map column/row coordinates.
# Each pool gives its center, horizontal/vertical reach in tiles, and color.
LIGHTING = {
    1: ((119, 153, 161), (
        (5, 11, 8, 5, (255, 238, 202)),
        (9, 5, 7, 4, (255, 233, 177)),
        (11, 14, 8, 5, (221, 248, 239)),
        (22, 7, 10, 7, (210, 235, 255)),
        (25, 12, 6, 5, (230, 255, 212)),
        (19, 21, 9, 5, (224, 220, 176)),
    )),
    2: ((143, 136, 149), (
        (4, 12, 7, 6, (251, 233, 183)),
        (11, 11, 7, 5, (226, 234, 253)),
        (12, 18, 6, 5, (255, 210, 149)),
        (17, 12, 6, 4, (230, 245, 240)),
        (21, 5, 8, 6, (228, 241, 255)),
        (25, 12, 7, 6, (216, 255, 210)),
    )),
    3: ((108, 145, 146), (
        (4, 10, 6, 6, (219, 244, 248)),
        (9, 10, 5, 5, (251, 231, 181)),
        (16, 11, 7, 6, (219, 241, 252)),
        (18, 5, 7, 5, (201, 238, 255)),
        (23, 10, 7, 5, (255, 202, 162)),
        (29, 14, 6, 5, (241, 225, 186)),
        (32, 5, 5, 6, (209, 255, 223)),
    )),
    4: ((130, 144, 146), (
        (5, 10, 7, 6, (252, 228, 173)),
        (10, 8, 5, 5, (216, 237, 255)),
        (14, 10, 6, 6, (216, 252, 220)),
        (20, 8, 5, 5, (255, 218, 175)),
        (25, 8, 6, 5, (206, 255, 225)),
    )),
    5: ((147, 123, 133), (
        (5, 6, 6, 5, (255, 230, 172)),
        (13, 10, 7, 6, (205, 233, 255)),
        (19, 6, 6, 5, (255, 209, 163)),
        (25, 9, 5, 5, (252, 185, 156)),
        (32, 9, 7, 6, (212, 255, 223)),
    )),
    6: ((115, 125, 151), (
        (6, 11, 7, 5, (220, 241, 255)),
        (15, 6, 6, 6, (255, 216, 156)),
        (23, 9, 6, 6, (206, 229, 255)),
        (30, 9, 5, 5, (255, 240, 183)),
        (32, 9, 4, 4, (255, 163, 148)),
        (36, 6, 5, 6, (207, 255, 218)),
    )),
}


class StageLighting:
    """Bake a small world-space light map once per loaded stage."""

    SAMPLE_SIZE = 8

    def __init__(self, number: int, tile_map: TileMap) -> None:
        self._number = number
        self._map = tile_map
        self._textures: tuple[pico2d.Image, pico2d.Image] | None = None
        self._signal: pico2d.Image | None = None

    def draw(
        self, camera: Camera, *, key_visible: bool, exit_unlocked: bool,
        active_switches: Iterable[tuple[int, int]],
    ) -> None:
        if self._textures is None:
            self._textures = self._bake()
        width = self._map.width * self._map.tile_size
        height = self._map.height * self._map.tile_size
        x, y = camera.world_to_screen(width / 2, height / 2)
        for texture in self._textures:
            texture.draw(x, y, width, height)
        if self._signal is None:
            self._signal = self._bake_signal()
        if key_visible:
            self._draw_signal(camera, self._map.key_position, (76, 53, 11), 1.6)
        if exit_unlocked:
            self._draw_signal(camera, self._map.exit_position, (23, 82, 48), 2.1)
        for tile in active_switches:
            self._draw_signal(camera, tile, (16, 67, 66), 1.7)

    def _draw_signal(
        self, camera: Camera, tile: tuple[int, int], color: tuple[int, int, int], size: float
    ) -> None:
        x, y = camera.world_to_screen(*self._map.position_for_tile(tile))
        sdl.SDL_SetTextureColorMod(self._signal.texture, *color)
        diameter = self._map.tile_size * size
        self._signal.draw(x, y, diameter, diameter)

    def _bake_signal(self) -> pico2d.Image:
        size = 32
        pixels = (ctypes.c_ubyte * (size * size * 4))()
        center = (size - 1) / 2
        for row in range(size):
            for column in range(size):
                distance = ((column - center) / center) ** 2 + ((row - center) / center) ** 2
                opacity = round(255 * max(0, 1 - distance) ** 3)
                offset = (row * size + column) * 4
                pixels[offset:offset + 4] = (255, 255, 255, opacity)
        return self._make_texture(size, size, pixels, sdl.SDL_BLENDMODE_ADD)

    def _bake(self) -> tuple[pico2d.Image, pico2d.Image]:
        tile_map = self._map
        width = math.ceil(tile_map.width * tile_map.tile_size / self.SAMPLE_SIZE)
        height = math.ceil(tile_map.height * tile_map.tile_size / self.SAMPLE_SIZE)
        ambient, pools = LIGHTING[self._number]
        pixels = (ctypes.c_ubyte * (width * height * 4))()
        glow = (ctypes.c_ubyte * (width * height * 4))()
        for row in range(height):
            map_y = (row + 0.5) * tile_map.height / height - 0.5
            for column in range(width):
                map_x = (column + 0.5) * tile_map.width / width - 0.5
                light = list(ambient)
                for x, y, reach_x, reach_y, color in pools:
                    distance = ((map_x - x) / reach_x) ** 2 + ((map_y - y) / reach_y) ** 2
                    if distance < 1:
                        weight = (1 - distance) ** 2
                        for channel, value in enumerate(color):
                            light[channel] = max(
                                light[channel], round(ambient[channel] + (value - ambient[channel]) * weight)
                            )
                offset = (row * width + column) * 4
                pixels[offset:offset + 4] = (*light, 255)
                glow[offset:offset + 4] = (
                    *(round((value - base) * 0.23) for value, base in zip(light, ambient)), 255,
                )

        return (
            self._make_texture(width, height, pixels, sdl.SDL_BLENDMODE_MOD),
            self._make_texture(width, height, glow, sdl.SDL_BLENDMODE_ADD),
        )

    @staticmethod
    def _make_texture(
        width: int, height: int, pixels: ctypes.Array, blend_mode: int
    ) -> pico2d.Image:
        texture = sdl.SDL_CreateTexture(
            sdl.renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_STATIC, width, height
        )
        if not texture:
            raise RuntimeError("Unable to create the stage light map.")
        if (
            sdl.SDL_UpdateTexture(texture, None, pixels, width * 4) != 0
            or sdl.SDL_SetTextureBlendMode(texture, blend_mode) != 0
            or sdl.SDL_SetTextureScaleMode(texture, sdl.SDL_ScaleModeLinear) != 0
        ):
            sdl.SDL_DestroyTexture(texture)
            raise RuntimeError("Unable to configure the stage light map.")
        return pico2d.Image(texture)
