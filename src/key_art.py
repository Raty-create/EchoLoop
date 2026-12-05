"""Upright golden keys that hover over the floor with a ground shadow."""

from __future__ import annotations

from math import cos, pi, sin

import pico2d
import pico2d.pico2d as sdl

from lab_art import LAB_OBJECTS_PATH, OBJECT_REGIONS
from light_texture import soft_glow_texture
from perspective import PerspectiveView

SHADOW_PATH = LAB_OBJECTS_PATH.with_name("character_shadow.png")
SHADOW_CROP = (654, 259, 863, 208)
KEY_REGION = OBJECT_REGIONS[4]
HUD_ICON_REGION = KEY_REGION


class KeyArt:
    """Draw a pickup key standing up off the floor, like the actors around it.

    The key floats at a small height, bobs gently and slowly turns about its
    vertical axis. Its shadow stays on the floor and tightens as the key rises,
    so the gap reads as depth in both the flat 2.5D view and the perspective
    projection.
    """

    WIDTH = 32
    HOVER = 14.0
    BOB = 3.0
    BOB_SECONDS = 1.8
    TURN_SECONDS = 3.6
    MIN_TURN_WIDTH = 0.28
    SHADOW_SIZE = (24, 8)
    SHADOW_ALPHA = 0.62
    HALO_SIZE = 30
    HALO_COLOR = (112, 78, 18)

    def __init__(self, tile_size: int) -> None:
        self.scale = tile_size / 40
        self._atlas: pico2d.Image | None = None
        self._shadow: pico2d.Image | None = None
        self._halo: pico2d.Image | None = None

    @classmethod
    def hover_height(cls, elapsed: float, phase: float = 0.0) -> float:
        """Height of the key's center above the floor at 40-pixel tiles."""
        wave = sin(2 * pi * (elapsed / cls.BOB_SECONDS + phase))
        return cls.HOVER + cls.BOB * wave

    @classmethod
    def turn(cls, elapsed: float, phase: float = 0.0) -> tuple[float, bool]:
        """Visible width fraction and whether the back of the key faces the camera."""
        facing = cos(2 * pi * (elapsed / cls.TURN_SECONDS + phase))
        return max(cls.MIN_TURN_WIDTH, abs(facing)), facing < 0

    def _load(self) -> None:
        self._atlas = pico2d.load_image(str(LAB_OBJECTS_PATH))
        self._shadow = pico2d.load_image(str(SHADOW_PATH))
        sdl.SDL_SetTextureColorMod(self._shadow.texture, 28, 26, 42)
        self._halo = soft_glow_texture(2)

    def draw(
        self, x: float, y: float, elapsed: float, phase: float = 0.0,
        view: PerspectiveView | None = None,
    ) -> None:
        """Draw the key whose floor contact point is the tile center ``(x, y)``."""
        if self._atlas is None:
            self._load()
        scale = self.scale
        height = self.hover_height(elapsed, phase)
        rise = (height - self.HOVER + self.BOB) / (2 * self.BOB)
        turn, flipped = self.turn(elapsed, phase)

        # The shadow shrinks and fades a little while the key is at the top.
        shadow_width = self.SHADOW_SIZE[0] * (0.45 + 0.55 * turn) * (1.05 - 0.18 * rise) * scale
        shadow_height = self.SHADOW_SIZE[1] * (1.05 - 0.18 * rise) * scale
        self._shadow.opacify(self.SHADOW_ALPHA * (1 - 0.3 * rise))
        self._shadow.clip_draw(*SHADOW_CROP, x, y - 1 * scale, shadow_width, shadow_height)

        key_height = self.WIDTH * scale * KEY_REGION[3] / KEY_REGION[2]
        width = self.WIDTH * scale * turn
        center_y = y + height * scale
        halo = self.HALO_SIZE * scale
        if view is not None:
            ground = (x, y)
            view.draw_billboard(self._halo, (0, 0, 32, 32), ground, (x, center_y, halo, halo),
                                tint=self.HALO_COLOR)
            view.draw_billboard(self._atlas, KEY_REGION, ground, (x, center_y, width, key_height),
                                flip_horizontal=flipped)
            return
        sdl.SDL_SetTextureColorMod(self._halo.texture, *self.HALO_COLOR)
        self._halo.draw(x, center_y, halo, halo)
        self._atlas.clip_composite_draw(*KEY_REGION, 0, "h" if flipped else "", x, center_y,
                                        width, key_height)
