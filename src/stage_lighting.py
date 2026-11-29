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

    def __init__(
        self, number: int, tile_map: TileMap, *,
        lantern_tiles: tuple[tuple[int, int], ...] | None = None,
    ) -> None:
        self._map = tile_map
        self._ambient, self._pools = LIGHTING[number]
        if lantern_tiles is not None:
            self._ambient = tuple(channel + 30 for channel in self._ambient)
            self._pools = ()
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
        self._lanterns = WallLanterns(number, tile_map, static_casters, lantern_tiles=lantern_tiles)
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
        self._exit_light.draw(camera, moving, strength)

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
        for texture in self._textures:
            self._draw_world_texture(texture, camera)
        if self._signal is None:
            self._signal = soft_glow_texture()
        if key_visible:
            self._draw_signal(camera, self._map.key_position, (76, 53, 11), 1.6)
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
        ambient, pools = self._ambient, self._pools
        width = math.ceil(tile_map.width * tile_map.tile_size / self.SAMPLE_SIZE) if pools else 1
        height = math.ceil(tile_map.height * tile_map.tile_size / self.SAMPLE_SIZE) if pools else 1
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
