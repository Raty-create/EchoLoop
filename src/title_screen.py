"""Animated title artwork and start prompt."""

from __future__ import annotations

import math
import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl


class TitleScreen:
    ART_PATH = Path(__file__).parents[1] / "assets" / "echoloop_title.png"
    TRAIL_PERIOD = 6.0
    PROMPT_PERIOD = 2.4
    EXIT_LIGHT_PERIOD = 5.2
    # Pixel coordinates in the title art, measured from the top left.
    # Each patch fades from its weighted center to a transparent outline.
    EXIT_LIGHT_PATCHES = (
        (
            (1506, 275), 1.0,
            ((1469, 195), (1546, 224), (1546, 391), (1469, 349)),
        ),
        (
            (1466, 403), 0.75,
            ((1454, 330), (1546, 377), (1548, 462), (1492, 552),
             (1360, 566), (1244, 506), (1304, 403)),
        ),
        (
            (1494, 148), 0.82,
            ((1462, 128), (1528, 151), (1528, 171), (1462, 150)),
        ),
    )

    def __init__(self) -> None:
        self.elapsed = 0.0
        self._art: pico2d.Image | None = None
        self._prompt: pico2d.Image | None = None

    def update(self, delta_time: float) -> None:
        self.elapsed += delta_time

    def draw(self, width: int, height: int) -> None:
        if self._art is None:
            self._art = pico2d.load_image(str(self.ART_PATH))
            self._prompt = self._load_prompt()

        scale = min(width / self._art.w, height / self._art.h)
        art_width, art_height = self._art.w * scale, self._art.h * scale
        left, bottom = (width - art_width) / 2, (height - art_height) / 2

        pico2d.draw_rectangle(0, 0, width, height, 12, 11, 25, filled=True)
        self._art.draw(width / 2, height / 2, art_width, art_height)

        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
        try:
            self._draw_exit_light(left, bottom, scale)
            self._draw_trails(left, bottom, art_width, art_height)
            if self._prompt is not None:
                self._draw_prompt(width / 2, bottom + art_height * 0.15)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)

    def _draw_exit_light(self, left: float, top: float, scale: float) -> None:
        elapsed = self.elapsed % self.EXIT_LIGHT_PERIOD
        dimness = 0.0
        for center, half_duration, depth in ((1.35, 0.16, 1), (1.72, 0.13, 0.72), (3.9, 0.22, 0.81)):
            distance = abs(elapsed - center) / half_duration
            if distance < 1:
                dimness = max(dimness, depth * (1 + math.cos(math.pi * distance)) / 2)
        if dimness == 0:
            return

        vertices = []
        for (x, y), strength, outline in self.EXIT_LIGHT_PATCHES:
            center_vertex = sdl.SDL_Vertex(
                sdl.SDL_FPoint(left + x * scale, top + y * scale),
                sdl.SDL_Color(24, 20, 34, round(160 * dimness * strength)),
                sdl.SDL_FPoint(),
            )
            edge_vertices = [
                sdl.SDL_Vertex(
                    sdl.SDL_FPoint(left + x * scale, top + y * scale),
                    sdl.SDL_Color(24, 20, 34, 0),
                    sdl.SDL_FPoint(),
                )
                for x, y in outline
            ]
            for first, second in zip(edge_vertices, edge_vertices[1:] + edge_vertices[:1]):
                vertices.extend((center_vertex, first, second))
        triangles = (sdl.SDL_Vertex * len(vertices))(*vertices)
        sdl.SDL_RenderGeometry(sdl.renderer, None, triangles, len(triangles), None, 0)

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
