"""Mouse controls drawn over the animated title artwork."""

from __future__ import annotations

import math
import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from effects import EffectLevel
from systems.collision import AABB, centered_bounds


class TitleMenu:
    INK = (241, 235, 228)
    PANEL = (18, 17, 32)
    BUTTON = (35, 33, 57)
    ACTIVE_BUTTON = (27, 48, 66)
    BORDER = (113, 103, 152)
    ACCENT = (135, 223, 230)
    QUIT_PROMPT = "정말로 종료하시겠습니까?"
    MAIN_LABELS = ("플레이", "설정", "종료")
    PRIMARY_LABELS = ("플레이", "아니오")
    # Main-page buttons that finish the menu with an action for the caller.
    ACTIONS = {"플레이": "play", "예": "quit"}
    OPEN_PAGES = {"설정": "settings", "사운드": "sound", "키 가이드": "key_guide", "종료": "confirm_exit"}
    PARENT_PAGE = {"settings": "main", "sound": "settings", "key_guide": "settings", "confirm_exit": "main"}
    # Page heading and panel half-height.
    SETTINGS_PAGES = {"settings": ("설정", 144), "sound": ("사운드", 130), "key_guide": ("키 가이드", 196)}
    KEY_GUIDE = (
        ("↑ ↓ ← →", "8방향 이동"),
        ("Space", "발판 누르기"),
        ("Enter", "기록 저장 및 분신 생성"),
        ("F", "가까운 문서 읽기·닫기"),
        ("R", "스테이지 다시 시작"),
        ("Esc", "일시정지·계속하기"),
    )
    # Settings sliders, top to bottom: attribute holding the percent, label and
    # the action returned to the caller when the value changes.
    SLIDERS = {
        "music": ("music_volume", "배경음 음량", "music_volume"),
        "effects": ("effects_volume", "효과음 음량", "volume"),
    }

    def __init__(self) -> None:
        self.page = "main"
        self.effects_volume = 100
        self.music_volume = 100
        self.effects_level = EffectLevel.FULL
        self._pointer = (-1, -1)
        self._hovered: str | None = None
        self._pressed: str | None = None
        self._dragging: str | None = None
        self._hover = dict.fromkeys((
            *self.MAIN_LABELS, "예", "아니오", "뒤로", "사운드", "키 가이드", "화면 효과",
        ), 0.0)
        self._font = None
        self._labels: dict[str, pico2d.Image] = {}

    def _buttons(self, width: int, height: int) -> dict[str, AABB]:
        x, y = width / 2, height / 2
        if self.page == "confirm_exit":
            return {
                "예": centered_bounds(x - 67, y - 35, 55, 20),
                "아니오": centered_bounds(x + 67, y - 35, 55, 20),
            }
        if self.page == "main":
            return self._main_buttons(width, height)
        _, half_height = self.SETTINGS_PAGES[self.page]
        buttons = {"뒤로": centered_bounds(x, y - half_height + 35, 55, 19)}
        if self.page == "settings":
            buttons.update({
                "사운드": centered_bounds(x, y + 52, 100, 19),
                "키 가이드": centered_bounds(x, y + 4, 100, 19),
                "화면 효과": centered_bounds(x, y - 53, 100, 19),
            })
        return buttons

    def _main_buttons(self, width: int, height: int) -> dict[str, AABB]:
        x = width / 2
        half_width = min(68, width / 7)
        spacing = 2 * half_width + 16
        return {
            label: centered_bounds(x + offset * spacing, height * 0.165, half_width, 21)
            for offset, label in zip((-1, 0, 1), self.MAIN_LABELS)
        }

    @staticmethod
    def _slider(width: int, height: int, name: str = "effects") -> AABB:
        offset = {"music": 42, "effects": -15}[name]
        return centered_bounds(width / 2, height / 2 + offset, min(149, width / 2 - 38), 3)

    def _show_page(self, page: str, width: int, height: int) -> None:
        self.page = page
        self._pressed = None
        self._dragging = None
        self._update_hover(width, height)

    def _update_hover(self, width: int, height: int) -> None:
        x, y = self._pointer
        self._hovered = next((
            label for label, (left, right, bottom, top) in self._buttons(width, height).items()
            if left <= x <= right and bottom <= y <= top
        ), None)

    def handle_event(self, event: pico2d.Event, width: int, height: int) -> str | None:
        if event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_ESCAPE:
            if self.page == "main":
                return self._escape_main_page(width, height)
            self._show_page(self.PARENT_PAGE[self.page], width, height)
            return None
        if event.type not in (pico2d.SDL_MOUSEMOTION, pico2d.SDL_MOUSEBUTTONDOWN,
                              pico2d.SDL_MOUSEBUTTONUP):
            return None

        self._pointer = event.x, height - 1 - event.y
        self._update_hover(width, height)
        moving = event.type == pico2d.SDL_MOUSEMOTION
        if not moving and event.button != pico2d.SDL_BUTTON_LEFT:
            return None
        if self.page == "sound":
            x, y = self._pointer
            if event.type == pico2d.SDL_MOUSEBUTTONDOWN:
                for name in self.SLIDERS:
                    left, right, bottom, top = self._slider(width, height, name)
                    if left - 10 <= x <= right + 10 and bottom - 10 <= y <= top + 10:
                        self._dragging = name
                        self._pressed = None
                        break
            if self._dragging is not None:
                name = self._dragging
                if event.type == pico2d.SDL_MOUSEBUTTONUP:
                    self._dragging = None
                left, right, _, _ = self._slider(width, height, name)
                attribute, _, action = self.SLIDERS[name]
                volume = round(100 * min(1, max(0, (x - left) / (right - left))))
                if volume != getattr(self, attribute):
                    setattr(self, attribute, volume)
                    return action
                return None
        if moving:
            return None
        if event.type == pico2d.SDL_MOUSEBUTTONDOWN:
            self._pressed = self._hovered
            return None

        clicked = self._pressed if self._pressed == self._hovered else None
        self._pressed = None
        if clicked in self.ACTIONS:
            return self.ACTIONS[clicked]
        if clicked == "화면 효과":
            self.effects_level = EffectLevel.next(self.effects_level)
            return "effects"
        page = self.PARENT_PAGE[self.page] if clicked in ("아니오", "뒤로") else self.OPEN_PAGES.get(clicked)
        if page is not None:
            self._show_page(page, width, height)
        return None

    def _escape_main_page(self, width: int, height: int) -> str | None:
        """Escape on the title asks whether to quit the game."""
        self._show_page("confirm_exit", width, height)
        return None

    def update(self, delta_time: float) -> None:
        weight = 1 - math.exp(-15 * delta_time)
        for label, hover in self._hover.items():
            target = float(label == self._hovered)
            self._hover[label] = hover + (target - hover) * weight

    def draw(self, width: int, height: int) -> None:
        if self.page != "main":
            x, y = width / 2, height / 2
            half_width = min(190, x - 12)
            pico2d.draw_rectangle(0, 0, width, height, 8, 7, 18, 172, filled=True)
            if self.page == "confirm_exit":
                self._box(centered_bounds(x, y, half_width, 78), self.PANEL, self.BORDER)
                self._draw_label(self.QUIT_PROMPT, x, y + 29, 1.12)
            else:
                title, half_height = self.SETTINGS_PAGES[self.page]
                if self.page == "key_guide":
                    half_width = min(224, x - 12)
                self._box(centered_bounds(x, y, half_width, half_height), self.PANEL, self.BORDER)
                self._draw_label(title, x, y + half_height - 30, 1.25)
                if self.page == "sound":
                    for name in self.SLIDERS:
                        self._draw_slider(width, height, name)
                elif self.page == "key_guide":
                    self._draw_key_guide(x - half_width + 21, x + half_width - 21, y + 112)
        for label, bounds in self._buttons(width, height).items():
            self._draw_button(label, bounds)

    def _draw_key_guide(self, left: float, right: float, top: float) -> None:
        key_width = min(112, (right - left) / 3)
        text_left = left + key_width + 20
        for index, (key, description) in enumerate(self.KEY_GUIDE):
            y = top - 42 * index
            pico2d.draw_rectangle(left, y - 17, right, y + 17, *self.BUTTON, filled=True)
            pico2d.draw_rectangle(left, y - 15, left + key_width, y + 15, *self.ACTIVE_BUTTON, filled=True)
            pico2d.draw_rectangle(left, y - 15, left + key_width, y + 15, *self.ACCENT)
            self._draw_label(key, left + key_width / 2, y, 0.9, max_width=key_width - 10)
            self._draw_label(description, text_left, y, 0.92, align_left=True, max_width=right - text_left - 8)

    def _draw_slider(self, width: int, height: int, name: str) -> None:
        left, right, bottom, top = self._slider(width, height, name)
        y = (bottom + top) / 2
        attribute, label, _ = self.SLIDERS[name]
        volume = getattr(self, attribute)
        thumb = left + (right - left) * volume / 100
        self._draw_label(label, left + 50, y + 26, 0.92)
        self._draw_label(f"{volume}%", right - 24, y + 26, 0.92)
        pico2d.draw_rectangle(left, bottom, right, top, *self.BORDER, filled=True)
        pico2d.draw_rectangle(left, bottom, thumb, top, *self.ACCENT, filled=True)
        self._box(centered_bounds(thumb, y, 6, 10), self.ACCENT, self.INK)

    def _draw_button(self, label: str, bounds: AABB) -> None:
        left, right, bottom, top = bounds
        x, y = (left + right) / 2, (bottom + top) / 2
        hover = self._hover[label]
        scale = 1 + 0.075 * hover
        edges = centered_bounds(x, y, (right - left) / 2 * scale, (top - bottom) / 2 * scale)
        left, right, bottom, top = edges
        primary = label in self.PRIMARY_LABELS
        border = self.ACCENT if primary else tuple(
            round(base + (accent - base) * hover) for base, accent in zip(self.BORDER, self.ACCENT)
        )
        self._box(edges, self.ACTIVE_BUTTON if primary else self.BUTTON, border)
        pico2d.draw_rectangle(left + 5, bottom + 9, left + 6, top - 9, *border, filled=True)
        text = f"{label}: {EffectLevel.LABELS[self.effects_level]}" if label == "화면 효과" else label
        self._draw_label(text, x, y + 1, scale)

    @staticmethod
    def _box(bounds: AABB, fill: tuple[int, int, int], border: tuple[int, int, int]) -> None:
        left, right, bottom, top = bounds
        pico2d.draw_rectangle(left + 2, bottom - 4, right + 2, top - 4,
                              7, 7, 16, 200, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, *fill, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, *border)

    def _draw_label(
        self, label: str, x: float, y: float, scale: float = 1, *,
        align_left: bool = False, max_width: float | None = None,
    ) -> None:
        if label not in self._labels:
            if self._font is None:
                font_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
                candidates = (font_dir / "malgunbd.ttf", font_dir / "malgun.ttf", Path("malgun.ttf"))
                for path in candidates:
                    self._font = sdl.TTF_OpenFont(os.fsencode(path), 20)
                    if self._font:
                        break
            if not self._font:
                return
            surface = sdl.TTF_RenderUTF8_Blended(self._font, label.encode(), sdl.SDL_Color(*self.INK, 255))
            if not surface:
                return
            try:
                texture = sdl.SDL_CreateTextureFromSurface(sdl.renderer, surface)
            finally:
                sdl.SDL_FreeSurface(surface)
            if not texture:
                return
            self._labels[label] = pico2d.Image(texture)
        image = self._labels[label]
        if max_width is not None:
            scale = min(scale, max_width / image.w)
        draw_width = image.w * scale
        image.draw(x + draw_width / 2 if align_left else x, y, draw_width, image.h * scale)

    def close(self) -> None:
        self._labels.clear()
        if self._font:
            sdl.TTF_CloseFont(self._font)
        self._font = None
