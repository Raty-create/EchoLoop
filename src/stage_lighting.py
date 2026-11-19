"""Static room lighting composited over the 2D world."""

from __future__ import annotations

import ctypes
import math
from collections.abc import Iterable

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from exit_art import EXIT_COLORS, exit_light_strength
from light_texture import make_light_texture, soft_glow_texture
from stages.tile_map import TileMap
from wall_lanterns import WallLanterns
from world_layer import WorldLayer


# Ambient color and pools of light in map column/row coordinates.
# Each pool gives its center, horizontal/vertical reach in tiles, and color.
LIGHTING = {
    1: ((137, 157, 163), (
        (5, 11, 8, 5, (244, 243, 216)),
        (9, 5, 7, 4, (219, 246, 228)),
        (11, 14, 8, 5, (222, 243, 241)),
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
    # Samples run back toward a light above and to the left of the walls.
    SHADOW_SAMPLES = ((0.18, 0.24, 112), (0.38, 0.48, 74), (0.58, 0.72, 38))

    def __init__(self, number: int, tile_map: TileMap) -> None:
        self._number = number
        self._map = tile_map
        self._textures: tuple[pico2d.Image, pico2d.Image, pico2d.Image] | None = None
        self._signal: pico2d.Image | None = None
        self._lanterns = WallLanterns(number, tile_map)

    def draw_floor_shadows(self, camera: Camera) -> None:
        if self._textures is None:
            self._textures = self._bake()
        self._draw_world_texture(self._textures[0], camera)

    def draw_wall_lanterns(self, camera: Camera, layer: WorldLayer) -> None:
        self._lanterns.draw(camera, layer)

    def _draw_world_texture(self, texture: pico2d.Image, camera: Camera) -> None:
        width = self._map.width * self._map.tile_size
        height = self._map.height * self._map.tile_size
        x, y = camera.world_to_screen(width / 2, height / 2)
        texture.draw(x, y, width, height)

    def draw(
        self, camera: Camera, *, key_visible: bool,
        active_switches: Iterable[tuple[int, int]],
    ) -> None:
        if self._textures is None:
            self._textures = self._bake()
        for texture in self._textures[1:]:
            self._draw_world_texture(texture, camera)
        if self._signal is None:
            self._signal = soft_glow_texture()
        if key_visible:
            self._draw_signal(camera, self._map.key_position, (76, 53, 11), 1.6)
        for tile in active_switches:
            self._draw_signal(camera, tile, (16, 67, 66), 1.7)

    def draw_exit_spill(self, camera: Camera) -> None:
        elapsed = self._map.exit_elapsed
        strength = exit_light_strength(elapsed)
        if strength == 0:
            return
        x, y = camera.world_to_screen(*self._map.position_for_tile(self._map.exit_position))
        scale = self._map.tile_size / 40
        if not (-50 * scale <= x <= camera.viewport_width + 50 * scale
                and -25 * scale <= y <= camera.playfield_height + 60 * scale):
            return
        if self._signal is None:
            self._signal = soft_glow_texture()
        tint = EXIT_COLORS[self._number - 1]
        sdl.SDL_SetTextureColorMod(
            self._signal.texture, *(round(channel * strength * 0.40) for channel in tint),
        )
        self._signal.draw(x, y - 8 * scale, 58 * scale, 36 * scale)
        wave = math.sin(elapsed * 2.5)
        sdl.SDL_SetTextureColorMod(
            self._signal.texture, *(round(channel * strength * (0.30 + wave * 0.06))
                                    for channel in tint),
        )
        self._signal.draw(x + wave * 2.5 * scale, y - 25 * scale,
                          (96 + wave * 7) * scale, 72 * scale)

    def _draw_signal(
        self, camera: Camera, tile: tuple[int, int], color: tuple[int, int, int], size: float
    ) -> None:
        x, y = camera.world_to_screen(*self._map.position_for_tile(tile))
        sdl.SDL_SetTextureColorMod(self._signal.texture, *color)
        diameter = self._map.tile_size * size
        self._signal.draw(x, y, diameter, diameter)

    def _bake(self) -> tuple[pico2d.Image, pico2d.Image, pico2d.Image]:
        tile_map = self._map
        width = math.ceil(tile_map.width * tile_map.tile_size / self.SAMPLE_SIZE)
        height = math.ceil(tile_map.height * tile_map.tile_size / self.SAMPLE_SIZE)
        ambient, pools = LIGHTING[self._number]
        pixels = (ctypes.c_ubyte * (width * height * 4))()
        glow = (ctypes.c_ubyte * (width * height * 4))()
        shadows = (ctypes.c_ubyte * (width * height * 4))()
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
                shadows[offset:offset + 4] = (9, 15, 29, self._shadow_opacity(map_x, map_y))
                pixels[offset:offset + 4] = (*light, 255)
                glow[offset:offset + 4] = (
                    *(round((value - base) * 0.23) for value, base in zip(light, ambient)), 255,
                )

        return (
            make_light_texture(width, height, shadows, sdl.SDL_BLENDMODE_BLEND),
            make_light_texture(width, height, pixels, sdl.SDL_BLENDMODE_MOD),
            make_light_texture(width, height, glow, sdl.SDL_BLENDMODE_ADD),
        )

    def _shadow_opacity(self, map_x: float, map_y: float) -> int:
        column = math.floor(map_x + 0.5)
        row = math.floor(map_y + 0.5)
        tile_map = self._map
        if tile_map.rows[row][column] == tile_map.WALL:
            return 0
        for offset_x, offset_y, opacity in self.SHADOW_SAMPLES:
            source_column = math.floor(map_x + 0.5 - offset_x)
            source_row = math.floor(map_y + 0.5 - offset_y)
            if (source_column >= 0 and source_row >= 0
                    and tile_map.rows[source_row][source_column] == tile_map.WALL):
                return opacity
        return 0
