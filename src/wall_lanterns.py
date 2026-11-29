"""Wall-mounted lanterns with local pools of light along the rooms below."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from lab_depth import LabDepthRoom, LabModel
from light_texture import soft_glow_texture
from perspective import PerspectiveView
from point_light import Occluder, PointLight, ShadowCaster
from vent_fan import COOLANT_FAN_MOUNTS, VentFan, fan_angle, rotating_fan_shadow
from world_layer import WorldLayer

if TYPE_CHECKING:
    from stages.tile_map import TileMap


LANTERN_ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_wall_lanterns.png"
# Authored mounts use the text map's top-left coordinates.
LANTERN_TILES = {
    1: ((5, 0), (19, 0), (8, 4), (12, 4), (8, 8), (12, 8), (24, 11), (26, 11),
        (3, 16), (6, 16), (21, 19), (25, 19)),
    2: ((6, 0), (24, 0), (4, 4), (9, 4), (3, 8), (9, 8), (21, 8), (24, 11),
        (26, 11), (20, 16), (25, 16), (7, 19)),
    3: ((5, 0), (20, 0), (8, 3), (31, 4), (33, 4), (18, 5), (28, 5), (2, 8),
        (25, 12), (30, 12), (3, 16), (11, 17), (20, 17), (31, 19)),
    4: ((6, 0), (16, 0), (25, 0), (6, 4), (14, 4), (4, 5), (17, 5), (22, 6),
        (26, 7), (7, 14), (13, 14), (24, 14)),
    5: ((6, 0), (23, 0), (32, 0), (13, 3), (4, 5), (20, 5), (7, 6), (32, 6),
        (34, 6), (29, 12), (12, 13), (19, 13)),
    6: ((5, 0), (16, 0), (25, 0), (32, 0), (15, 4), (4, 5), (9, 5), (18, 5),
        (30, 5), (34, 5), (23, 6), (35, 11), (5, 14), (24, 14), (15, 16), (33, 16)),
}
REGIONS = (
    (129, 547, 288, 422), (614, 547, 308, 422), (1080, 559, 365, 407),
    (94, 57, 353, 399), (585, 57, 366, 399), (1084, 56, 356, 399),
)
HEIGHTS = (15, 20, 17, 16, 17, 16)
LIGHT_TINTS = ((240, 215, 170), (232, 169, 109), (104, 211, 213),
               (238, 198, 103), (246, 170, 116), (161, 154, 236))


def mounted_lantern_tiles(number: int, tile_map: TileMap) -> tuple[tuple[int, int], ...]:
    authored = tuple((column, row - 1) for marker in ("L", "F")
                     for column, row in tile_map._find_tiles(marker))
    return tuple(
        (column, row) for column, row in authored or LANTERN_TILES[number]
        if 0 <= column < tile_map.width and 0 <= row < tile_map.height - 1
        and tile_map.rows[row][column] == tile_map.WALL
        and tile_map.rows[row + 1][column] in (tile_map.FLOOR, "L", "F")
    )


class WallLanterns:
    def __init__(self, number: int, tile_map: TileMap, static_casters: tuple[Occluder, ...]) -> None:
        style = number - 1
        self._region = REGIONS[style]
        self._height = HEIGHTS[style]
        self._tint = LIGHT_TINTS[style]
        self._scale = tile_map.tile_size / 40
        fan_tiles = {(column, row - 1) for column, row in tile_map._find_tiles("F")} or COOLANT_FAN_MOUNTS
        mounts = [
            (*tile_map.position_for_tile(tile), number == 3 and tile in fan_tiles)
            for tile in mounted_lantern_tiles(number, tile_map)
        ]
        # Leave the central hinge clear while lighting the moving leaf from its side.
        for marker in (tile_map.DOOR, tile_map.SLIDING_WALL):
            for column, row in tile_map._find_tiles(marker):
                if row > 0 and tile_map.rows[row - 1][column] == tile_map.WALL:
                    x, y = tile_map.position_for_tile((column, row - 1))
                    mounts.append((x - 13 * self._scale, y, False))
        self._lights = tuple(
            (x, y, is_fan, PointLight(x, y - 21 * self._scale, self._scale, self._tint,
                                      static_casters, lens_radius=3.0 if is_fan else 7.5))
            for x, y, is_fan in mounts
        )
        self._fan = VentFan() if number == 3 else None
        self._atlas: pico2d.Image | None = None
        self._glow: pico2d.Image | None = None

    def draw(
        self, camera: Camera, layer: WorldLayer, casters: tuple[ShadowCaster, ...], elapsed: float,
    ) -> None:
        s = self._scale
        for x, y, is_fan, light in self._lights:
            angle = fan_angle(elapsed, x / (90 * s)) if is_fan else 0.0
            local = casters + (rotating_fan_shadow(x, y - 21 * s, s, angle),) if is_fan else casters
            light.draw(camera, local)
            screen_x, screen_y = camera.world_to_screen(x, y)
            if not (-49 * s <= screen_x <= camera.viewport_width + 49 * s
                    and -10 * s <= screen_y <= camera.playfield_height + 29 * s):
                continue
            if self._glow is None:
                self._glow = soft_glow_texture(falloff=2.2)
                sdl.SDL_SetTextureColorMod(self._glow.texture, *self._tint)
            if isinstance(camera, PerspectiveView):
                face_y = screen_y - 20 * s
                if is_fan:
                    layer.add(y - 20.5 * s, self._draw_raised_fan_mount, screen_x, face_y, angle, camera)
                else:
                    layer.add(y - 20.5 * s, self._draw_raised_mount, screen_x, face_y, camera)
                continue
            if is_fan:
                layer.add(y - 20.5 * s, self._draw_fan_mount, screen_x, screen_y - 10 * s, angle)
            else:
                if self._atlas is None:
                    self._atlas = pico2d.load_image(str(LANTERN_ATLAS_PATH))
                layer.add(y - 20.5 * s, self._draw_mount, screen_x, screen_y - 10 * s)

    def _draw_raised_mount(self, x: float, y: float, view: PerspectiveView) -> None:
        s = self._scale
        model = LabModel(x, y, s, view)
        block, panel = model.block, model.panel
        top = 10 + self._height
        steel = (130, 155, 149), (71, 91, 96), (86, 109, 112)
        rim = tuple(round(0.63 * channel) for channel in self._tint)
        block(-6.5, -2, 6.5, 0, 8, top + 2, *steel)
        block(-6, -8, 6, -2, 10, top, *steel)
        block(-6.5, -9, 6.5, -1, top - 3, top + 1, (161, 176, 166), rim, (111, 137, 134))
        block(-6, -9, 6, -1, 10, 12, *steel)
        block(-4, -9, 4, -7, 12, top - 4, self._tint, self._tint, rim)
        panel(-2.4, 2.4, 13, top - 5, -9,
              tuple(round(0.72 * channel + 0.28 * 255) for channel in self._tint))
        glow_x, glow_y = model.point(0, -9, (12 + top - 4) / 2)
        self._glow.opacify(0.31)
        self._glow.draw(glow_x, glow_y, 23 * s, 24 * s)

    def _draw_raised_fan_mount(self, x: float, y: float, angle: float, view: PerspectiveView) -> None:
        s = self._scale
        self._fan.draw_raised(x, y, s, angle, view)
        glow_x, glow_y = view.raised_point(x, y + VentFan.BLADE_DEPTH * s,
                                          VentFan.HUB_HEIGHT * s * LabDepthRoom.Z_SCALE)
        self._glow.opacify(0.28)
        self._glow.draw(glow_x, glow_y, 22 * s, 21 * s)

    def _draw_mount(self, x: float, y: float) -> None:
        s = self._scale
        self._glow.opacify(0.26)
        self._glow.draw(x, y - 2 * s, 40 * s, 31 * s)
        height = self._height * s
        width = height * self._region[2] / self._region[3]
        self._atlas.clip_draw(*self._region, x, y, width, height)
        self._glow.opacify(0.18)
        self._glow.draw(x, y - s, width * 0.9, height * 0.72)

    def _draw_fan_mount(self, x: float, y: float, angle: float) -> None:
        s = self._scale
        self._glow.opacify(0.26)
        self._glow.draw(x, y - 4 * s, 45 * s, 36 * s)
        self._fan.draw_housing(x, y, s)
        self._glow.opacify(0.37)
        self._glow.draw(x, y, 22 * s, 22 * s)
        self._fan.draw_blades(x, y, s, angle)
