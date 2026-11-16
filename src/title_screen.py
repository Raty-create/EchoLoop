"""Animated title artwork and start prompt."""

from __future__ import annotations

import ctypes
import math
import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl


class TitleScreen:
    ART_PATH = Path(__file__).parents[1] / "assets" / "echoloop_title.png"
    TRAIL_PERIOD = 6.0
    PROMPT_PERIOD = 2.4
    EXIT_LIGHT_PERIOD = 8.6
    # Source-space bounds and feather distances for the lamp, opening and floor.
    EXIT_LIGHT_BOUNDS = (1298, 119, 1554, 542)
    EXIT_LIGHT_REGIONS = (
        (1455, 119, 1536, 179, 7, 0.82),
        (1428, 188, 1554, 392, 10, 1.0),
        (1298, 330, 1554, 542, 45, 0.62),
    )

    def __init__(self) -> None:
        self.elapsed = 0.0
        self._art: pico2d.Image | None = None
        self._prompt: pico2d.Image | None = None
        self._exit_light: pico2d.Image | None = None

    def update(self, delta_time: float) -> None:
        self.elapsed += delta_time

    def draw(self, width: int, height: int) -> None:
        if self._art is None:
            self._art = pico2d.load_image(str(self.ART_PATH))
            self._prompt = self._load_prompt()
            self._exit_light = self._load_exit_light()

        scale = min(width / self._art.w, height / self._art.h)
        art_width, art_height = self._art.w * scale, self._art.h * scale
        left, bottom = (width - art_width) / 2, (height - art_height) / 2

        pico2d.draw_rectangle(0, 0, width, height, 12, 11, 25, filled=True)
        self._art.draw(width / 2, height / 2, art_width, art_height)

        self._draw_exit_light(left, bottom, scale)

        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
        try:
            self._draw_trails(left, bottom, art_width, art_height)
            if self._prompt is not None:
                self._draw_prompt(width / 2, bottom + art_height * 0.15)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)

    def _draw_exit_light(self, left: float, bottom: float, scale: float) -> None:
        if self._exit_light is None:
            return
        elapsed = self.elapsed % self.EXIT_LIGHT_PERIOD
        for center, half_duration, depth in ((2.1, 0.52, 0.32), (6.3, 0.69, 0.21)):
            distance = abs(elapsed - center) / half_duration
            if distance < 1:
                dimness = depth * (1 + math.cos(math.pi * distance)) / 2
                x0, y0, x1, y1 = self.EXIT_LIGHT_BOUNDS
                self._exit_light.opacify(dimness)
                self._exit_light.draw(
                    left + (x0 + x1) / 2 * scale,
                    bottom + (self._art.h - (y0 + y1) / 2) * scale,
                    self._exit_light.w * scale, self._exit_light.h * scale,
                )
                return

    @classmethod
    def _load_exit_light(cls) -> pico2d.Image | None:
        """Build a reusable dimming mask from the painted warm highlights."""
        source = sdl.IMG_Load(os.fsencode(cls.ART_PATH))
        if not source:
            return None
        rgba = sdl.SDL_ConvertSurfaceFormat(source, sdl.SDL_PIXELFORMAT_RGBA32, 0)
        sdl.SDL_FreeSurface(source)
        if not rgba:
            return None

        x0, y0, x1, y1 = cls.EXIT_LIGHT_BOUNDS
        width, height = x1 - x0, y1 - y0
        pitch = width * 4
        overlay = bytearray(pitch * height)
        try:
            if sdl.SDL_LockSurface(rgba) != 0:
                return None
            try:
                surface = rgba.contents
                for left, top, right, bottom, feather, strength in cls.EXIT_LIGHT_REGIONS:
                    for y in range(top, bottom):
                        row = ctypes.string_at(
                            surface.pixels + y * surface.pitch + left * 4,
                            (right - left) * 4,
                        )
                        for x in range(left, right):
                            index = (x - left) * 4
                            red, green, blue = row[index:index + 3]
                            if green <= 130 or red - blue <= 12:
                                continue
                            brightness = min(1.0, (green - 130) / 87)
                            warmth = min(1.0, (red - blue - 12) / 34)
                            edge = min(x - left, right - 1 - x, y - top, bottom - 1 - y)
                            fade = min(1.0, edge / feather)
                            alpha = round(255 * strength * brightness * warmth * fade)
                            pixel = (y - y0) * pitch + (x - x0) * 4 + 3
                            overlay[pixel] = max(overlay[pixel], alpha)
            finally:
                sdl.SDL_UnlockSurface(rgba)
        finally:
            sdl.SDL_FreeSurface(rgba)

        texture = sdl.SDL_CreateTexture(
            sdl.renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_STATIC,
            width, height,
        )
        if not texture:
            return None
        pixels = (ctypes.c_ubyte * len(overlay)).from_buffer(overlay)
        if (
            sdl.SDL_UpdateTexture(texture, None, pixels, pitch) != 0
            or sdl.SDL_SetTextureBlendMode(texture, sdl.SDL_BLENDMODE_BLEND) != 0
        ):
            sdl.SDL_DestroyTexture(texture)
            return None
        return pico2d.Image(texture)

    def _draw_trails(self, left: float, bottom: float, width: float, height: float) -> None:
        phase = self.elapsed / self.TRAIL_PERIOD * math.tau
        for offset, color in ((0.0, (93, 239, 255)), (math.pi, (255, 91, 139))):
            for step in reversed(range(12)):
                strength = 1.0 - step / 12
                angle = phase + offset - step * 0.065
                # This tilted ellipse follows the time trace painted on the floor.
                x = left + width * (0.485 + 0.26 * math.cos(angle))
                y = bottom + height * (0.535 + 0.13 * math.sin(angle) + 0.08 * math.cos(angle))
                length = height * (0.004 + 0.018 * strength)
                thickness = height * (0.0015 + 0.004 * strength)
                alpha = round(205 * strength**1.5)
                pico2d.draw_rectangle(
                    x - length / 2, y - thickness / 2,
                    x + length / 2, y + thickness / 2,
                    *color, alpha, filled=True,
                )

    def _draw_prompt(self, x: float, y: float) -> None:
        half_width = self._prompt.w / 2 + 24
        half_height = self._prompt.h / 2 + 7
        pico2d.draw_rectangle(
            x - half_width, y - half_height, x + half_width, y + half_height,
            9, 11, 26, 185, filled=True,
        )
        pulse = 0.80 + 0.20 * math.cos(self.elapsed / self.PROMPT_PERIOD * math.tau)
        self._prompt.opacify(pulse)
        self._prompt.draw(x, y)

    @staticmethod
    def _load_prompt() -> pico2d.Image | None:
        """Cache the instruction as a texture so it can fade without re-rendering text."""
        font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for path in (font_dir / "malgunbd.ttf", font_dir / "arialbd.ttf", Path("arial.ttf")):
            try:
                font = pico2d.load_font(str(path), 18)
            except OSError:
                continue
            try:
                surface = sdl.TTF_RenderUTF8_Blended(
                    font.font, b"PRESS ENTER", sdl.SDL_Color(235, 242, 255, 255)
                )
            finally:
                sdl.TTF_CloseFont(font.font)
            if surface:
                try:
                    texture = sdl.SDL_CreateTextureFromSurface(sdl.renderer, surface)
                finally:
                    sdl.SDL_FreeSurface(surface)
                if texture:
                    return pico2d.Image(texture)
        return None
