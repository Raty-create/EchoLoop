"""Closing monologue shown on a black screen after the final stage."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl


Color = tuple[int, int, int]


class EndingScreen:
    """Fade monologue pages in and out, then report that the ending is over."""

    PAGES: tuple[tuple[str, ...], ...] = (
        ("문이 열리고, 처음으로 아무 소리도 들리지 않았다.",
         "등 뒤를 따라오던 발소리마저."),
        ("에코 챔버에서 얼마나 오래 있었는지 모르겠다.",
         "몇 번을 기록하고, 몇 번을 처음부터 다시 걸었는지도."),
        ("파랗게 빛나던 그들은 내가 남기고 온 걸음이었다.",
         "나 대신 발판 위에 서서, 끝까지 문을 붙잡아 주었다."),
        ("그리고 시간이 다하면, 붉게 물든 채 나를 쫓아왔다.",
         "그들을 가시 위로 이끈 것도 결국 나였다."),
        ("내가 남긴 것은 언젠가 반드시 나에게 돌아온다.",
         "이 연구소가 끝까지 가르쳐 준 건 그것 하나였다."),
        ("이제 더는 아무것도 기록하지 않는다.",
         "이 걸음은, 오직 나의 것이다."),
        ("그런데 왜, 이 길이 처음 걷는 길 같지 않을까.",),
    )
    FADE_IN_SECONDS = 1.0
    HOLD_SECONDS = 3.2
    FADE_OUT_SECONDS = 0.8
    FONT_SIZE = 22
    LINE_SPACING = 38
    TEXT_COLOR: Color = (226, 232, 244)
    ECHO_COLOR: Color = (108, 190, 255)

    def __init__(self) -> None:
        self.page = 0
        self.page_elapsed = 0.0
        self.finished = False
        self._font = None
        self._font_loaded = False
        self._labels: dict[tuple[int, int], pico2d.Image] = {}

    @property
    def page_seconds(self) -> float:
        return self.FADE_IN_SECONDS + self.HOLD_SECONDS + self.FADE_OUT_SECONDS

    @property
    def total_seconds(self) -> float:
        return self.page_seconds * len(self.PAGES)

    def update(self, delta_time: float) -> None:
        if self.finished:
            return
        self.page_elapsed += delta_time
        while self.page_elapsed >= self.page_seconds - 1e-9:
            self.page_elapsed -= self.page_seconds
            self.page += 1
            if self.page >= len(self.PAGES):
                self.page = len(self.PAGES) - 1
                self.page_elapsed = self.page_seconds
                self.finished = True
                return

    def skip(self) -> None:
        """Start fading out the current page; a second press while fading moves on."""
        if self.finished:
            return
        fade_out_start = self.FADE_IN_SECONDS + self.HOLD_SECONDS
        if self.page_elapsed < fade_out_start:
            # Keep the current opacity continuous when cutting a fade-in short.
            self.page_elapsed = fade_out_start + self.FADE_OUT_SECONDS * (1 - self.opacity)
        else:
            self.update(self.page_seconds - self.page_elapsed)

    @property
    def opacity(self) -> float:
        elapsed = self.page_elapsed
        if elapsed < self.FADE_IN_SECONDS:
            progress = elapsed / self.FADE_IN_SECONDS
        elif elapsed < self.FADE_IN_SECONDS + self.HOLD_SECONDS:
            progress = 1.0
        else:
            remaining = self.page_seconds - elapsed
            progress = max(0.0, remaining / self.FADE_OUT_SECONDS)
        return progress * progress * (3 - 2 * progress)

    def draw(self, width: int, height: int) -> None:
        pico2d.draw_rectangle(0, 0, width, height, 0, 0, 0, filled=True)
        if self.finished:
            return
        opacity = self.opacity
        if opacity <= 0:
            return
        lines = self.PAGES[self.page]
        color = self.ECHO_COLOR if self.page == len(self.PAGES) - 1 else self.TEXT_COLOR
        top = height / 2 + (len(lines) - 1) * self.LINE_SPACING / 2
        for index, line in enumerate(lines):
            label = self._label(self.page, index, line, color)
            if label is None:
                continue
            label.opacify(opacity)
            label.draw(width / 2, top - index * self.LINE_SPACING)

    def _label(self, page: int, index: int, text: str, color: Color) -> pico2d.Image | None:
        cached = self._labels.get((page, index))
        if cached is not None:
            return cached
        font = self._get_font()
        if font is None:
            return None
        surface = sdl.TTF_RenderUTF8_Blended(font, text.encode("utf-8"), sdl.SDL_Color(*color, 255))
        if not surface:
            return None
        try:
            texture = sdl.SDL_CreateTextureFromSurface(sdl.renderer, surface)
        finally:
            sdl.SDL_FreeSurface(surface)
        if not texture:
            return None
        image = pico2d.Image(texture)
        self._labels[page, index] = image
        return image

    def _get_font(self):
        if self._font_loaded:
            return self._font
        self._font_loaded = True
        font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for path in (font_dir / "malgun.ttf", Path("malgun.ttf")):
            font = sdl.TTF_OpenFont(os.fsencode(path), self.FONT_SIZE)
            if font:
                self._font = font
                break
        return self._font

    def close(self) -> None:
        """Release label textures and the font while SDL is still active."""
        self._labels.clear()
        if self._font:
            sdl.TTF_CloseFont(self._font)
        self._font = None
        self._font_loaded = False
