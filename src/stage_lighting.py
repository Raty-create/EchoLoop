"""Static room lighting composited over the 2D world."""

from __future__ import annotations

import ctypes
import math
from collections.abc import Iterable

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from entities.player import PlayerState
from exit_art import EXIT_COLORS, exit_light_strength
from light_texture import make_light_texture, soft_glow_texture
from point_light import Occluder, PointLight, ShadowCaster
from shadow_shapes import ActorShadow
from stages.tile_map import TileMap
from systems.collision import centered_bounds
from wall_lanterns import WallLanterns
from world_layer import WorldLayer


# Ambient color and pools of light in map column/row coordinates.
# Each pool gives its center, horizontal/vertical reach in tiles, and color.
LIGHTING = {
    1: ((156, 170, 172), (
        (28, 27, 9, 6, (244, 243, 216)), (6, 8, 6, 5, (219, 246, 228)),
        (59, 7, 6, 5, (221, 242, 236)), (5, 46, 6, 4, (224, 220, 176)),
    )),
    2: ((156, 148, 165), (
        (11, 30, 6, 5, (222, 218, 240)), (30, 42, 6, 5, (229, 210, 175)),
        (41, 27, 7, 4, (244, 226, 203)), (73, 21, 6, 5, (212, 240, 222)),
    )),
    3: ((126, 157, 162), (
        (7, 24, 8, 5, (215, 241, 248)), (15, 24, 7, 5, (250, 231, 181)),
        (36, 24, 10, 4, (210, 230, 241)), (65, 18, 6, 6, (199, 232, 252)),
    )),
    4: ((147, 160, 157), (
        (11, 24, 7, 6, (248, 226, 177)), (23, 31, 6, 5, (210, 235, 252)),
        (48, 6, 8, 5, (220, 242, 225)), (45, 47, 7, 5, (244, 219, 184)),
        (67, 26, 8, 6, (244, 227, 169)),
    )),
    5: ((162, 141, 147), (
        (19, 29, 8, 6, (247, 220, 175)), (30, 8, 6, 5, (218, 231, 251)),
        (7, 49, 7, 6, (242, 202, 167)), (41, 29, 12, 4, (245, 203, 172)),
        (62, 29, 8, 5, (218, 233, 192)),
    )),
    6: ((138, 147, 171), (
        (8, 30, 7, 6, (210, 226, 250)), (23, 30, 8, 5, (242, 221, 184)),
        (33, 30, 8, 7, (203, 226, 250)), (50, 30, 9, 5, (245, 183, 161)),
        (47, 7, 7, 5, (207, 241, 226)),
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
        scale = tile_map.tile_size / 40
        heights = {tile_map.WALL: 57 * scale, tile_map.EQUIPMENT: 43 * scale,
                   tile_map.SERVICE_PROP: 38 * scale}
        static_casters = tuple(
            Occluder(tile_map.bounds_for_tile((column, row)), heights[tile])
            for row, tiles in enumerate(tile_map.rows)
            for column, tile in enumerate(tiles) if tile in heights
        )
        self._lanterns = WallLanterns(number, tile_map, static_casters)
        self._exit_light = None
        if tile_map.exit_position is not None:
            x, y = tile_map.position_for_tile(tile_map.exit_position)
            self._exit_light = PointLight(x, y + 6 * scale, scale, EXIT_COLORS[number - 1],
                                          static_casters, reach=96, strength=0.54)

    def draw_point_lights(self, camera: Camera, layer: WorldLayer) -> None:
        casters: list[ShadowCaster] = list(layer.gate_occluders)
        for actor in layer.actors:
            left, right, bottom, top = actor.collision_bounds
            x, y = (left + right) / 2, (bottom + top) / 2
            if actor.state is PlayerState.DEAD:
                footprint = centered_bounds(x, y, (right - left) * 0.41, (top - bottom) * 0.42)
                casters.append(Occluder(footprint, actor.RENDER_SIZE * 0.24))
            else:
                casters.append(ActorShadow(x, y, actor.RENDER_SIZE / 48, actor.shadow_step,
                                           actor.pressing_plate))
        moving = tuple(casters)
        self._lanterns.draw(camera, layer, moving, self._map.environment_elapsed)
        elapsed = self._map.exit_elapsed
        strength = exit_light_strength(elapsed) * (0.93 + 0.07 * math.sin(2.5 * elapsed))
        if self._exit_light is not None:
            self._exit_light.draw(camera, moving, strength)

    def _draw_world_texture(self, texture: pico2d.Image, camera: Camera) -> None:
        width = self._map.width * self._map.tile_size
        height = self._map.height * self._map.tile_size
        x, y = camera.world_to_screen(width / 2, height / 2)
        texture.draw(x, y, width, height)

    def draw(
        self, camera: Camera, *, collected_keys: set[tuple[int, int]],
        active_switches: Iterable[tuple[int, int]],
    ) -> None:
        if self._textures is None:
            self._textures = self._bake()
        for texture in self._textures:
            self._draw_world_texture(texture, camera)
        if self._signal is None:
            self._signal = soft_glow_texture()
        for tile in self._map.key_locations:
            if tile not in collected_keys:
                self._draw_signal(camera, tile, (76, 53, 11), 1.6)
        for tile in active_switches:
            self._draw_signal(camera, tile, (16, 67, 66), 1.7)

    def _draw_signal(
        self, camera: Camera, tile: tuple[int, int], color: tuple[int, int, int], size: float
    ) -> None:
        x, y = camera.world_to_screen(*self._map.position_for_tile(tile))
        sdl.SDL_SetTextureColorMod(self._signal.texture, *color)
        diameter = self._map.tile_size * size
        self._signal.draw(x, y, diameter, diameter)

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
            make_light_texture(width, height, pixels, sdl.SDL_BLENDMODE_MOD),
            make_light_texture(width, height, glow, sdl.SDL_BLENDMODE_ADD),
        )
