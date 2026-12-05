"""Large "STAGE n" title that greets each stage and slowly fades away."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

Color = tuple[int, int, int]


class StageBanner:
    """Show the stage number in the middle of the screen, then fade it out.

    The banner is purely visual: gameplay runs underneath it from the first
    frame, so it never delays the player.
    """

    HOLD_SECONDS = 1.2
    FADE_SECONDS = 1.3
    # The number drifts up a little while it fades, like a readout powering down.
    DRIFT = 10
    FONT_SIZE = 66
    TEXT_COLOR: Color = (226, 234, 246)
    BAND_COLOR: Color = (9, 12, 20)
    BAND_ALPHA = 150
    RULE_WIDTH = 150

    def __init__(self) -> None:
        self.number: int | None = None
        self.elapsed = 0.0
        self.accent: Color = (108, 190, 255)
        self._fonts: dict[int, pico2d.Font | None] = {}
        self._labels: dict[str, tuple[tuple[str, Color], pico2d.Image]] = {}

    @property
    def active(self) -> bool:
        return self.number is not None

    @property
    def text(self) -> str | None:
        return None if self.number is None else f"STAGE {self.number}"

    def show(self, number: int, accent: Color | None = None) -> None:
        """Start the banner for a freshly entered stage."""
        self.number = number
        self.elapsed = 0.0
        if accent is not None:
            self.accent = accent

    def hide(self) -> None:
        self.number = None
        self.elapsed = 0.0

    def update(self, delta_time: float) -> None:
        if self.number is None:
            return
        self.elapsed += delta_time
        if self.elapsed >= self.HOLD_SECONDS + self.FADE_SECONDS - 1e-9:
            self.hide()

    @property
    def opacity(self) -> float:
        """1 while holding, then an eased fall to 0 over the fade."""
        if self.number is None:
            return 0.0
        if self.elapsed <= self.HOLD_SECONDS:
            return 1.0
        progress = min(1.0, (self.elapsed - self.HOLD_SECONDS) / self.FADE_SECONDS)
        remaining = 1.0 - progress
        return remaining * remaining * (3 - 2 * remaining)

    @property
    def rise(self) -> float:
        """Upward drift in pixels, growing as the banner fades."""
        return self.DRIFT * (1.0 - self.opacity) if self.number is not None else 0.0

    def draw(self, width: int, height: int) -> None:
        opacity = self.opacity
        if opacity <= 0.0:
            return
        title = self._label("title", self.text, self.TEXT_COLOR, self.FONT_SIZE)
        if title is None:
            return
        center_x = width / 2
        center_y = height / 2 + self.rise

        band_half = title.h // 2 + 30
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            pico2d.draw_rectangle(0, center_y - band_half, width, center_y + band_half,
                                  *self.BAND_COLOR, round(self.BAND_ALPHA * opacity), filled=True)
            rule_alpha = round(220 * opacity)
            gap = title.w / 2 + 22
            for direction in (-1, 1):
                inner = center_x + direction * gap
                outer = inner + direction * self.RULE_WIDTH
                pico2d.draw_rectangle(min(inner, outer), center_y - 1, max(inner, outer),
                                      center_y + 1, *self.accent, rule_alpha, filled=True)
                pico2d.draw_rectangle(inner - 3, center_y - 3, inner + 3, center_y + 3,
                                      *self.accent, rule_alpha, filled=True)
            for edge in (center_y - band_half, center_y + band_half - 1):
                pico2d.draw_rectangle(0, edge, width, edge + 1, *self.accent,
                                      round(90 * opacity), filled=True)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_NONE)

        title.opacify(opacity)
        title.draw(center_x, center_y)

    def _font(self, size: int) -> pico2d.Font | None:
        if size in self._fonts:
            return self._fonts[size]
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        font = None
        for candidate in (str(fonts / "malgunbd.ttf"), str(fonts / "malgun.ttf"),
                          "malgunbd.ttf", "malgun.ttf", "arialbd.ttf", "arial.ttf"):
            try:
                font = pico2d.load_font(candidate, size)
                break
            except OSError:
                continue
        self._fonts[size] = font
        return font

    def _label(self, slot: str, text: str, color: Color, size: int) -> pico2d.Image | None:
        """Rebuild a text texture only when the stage (and so its text) changes."""
        key = (text, color)
        cached = self._labels.get(slot)
        if cached is not None and cached[0] == key:
            return cached[1]
        font = self._font(size)
        if font is None:
            return None
        surface = sdl.TTF_RenderUTF8_Blended(
            font.font, text.encode("utf-8"), sdl.SDL_Color(*color, 255)
        )
        if not surface:
            return None
        try:
            texture = sdl.SDL_CreateTextureFromSurface(sdl.renderer, surface)
        finally:
            sdl.SDL_FreeSurface(surface)
        if not texture:
            return None
        sdl.SDL_SetTextureBlendMode(texture, pico2d.SDL_BLENDMODE_BLEND)
        image = pico2d.Image(texture)
        self._labels[slot] = key, image
        return image

    def close(self) -> None:
        """Release textures and fonts while SDL is still active."""
        self._labels.clear()
        for font in self._fonts.values():
            if font is not None:
                sdl.TTF_CloseFont(font.font)
        self._fonts.clear()
