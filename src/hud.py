"""Compact key and awakening status in the top-right corner of the playfield."""

from __future__ import annotations

import math
import os
import time
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from clue_document import ClueDocument
from entities.clone import CloneState
from key_art import HUD_ICON_REGION
from lab_art import LAB_OBJECTS_PATH
from stages.stage1 import Stage1
from stages.stage2 import Stage2
from stages.stage3 import Stage3
from stages.stage4 import Stage4
from systems.input_recorder import BASE_AWAKENING_SECONDS, MIN_AWAKENING_SECONDS

Color = tuple[int, int, int]
Timer = tuple[str, float]


class Hud:
    """Overlay only live state; stage objectives live in the desk journals."""

    # The HUD floats over the playfield, so the camera needs no reserved top band.
    HEIGHT = 0
    FONT_SIZE = 17
    MARGIN = 14
    PADDING = 12
    PANEL_WIDTH = 176
    PANEL_ALPHA = 196
    PANEL_COLOR: Color = (13, 18, 29)
    BORDER_COLOR: Color = (63, 80, 108)
    TEXT_COLOR: Color = (201, 213, 229)
    MUTED_COLOR: Color = (159, 178, 202)
    WARNING_COLOR: Color = (255, 131, 126)
    REPLAY_COLOR: Color = (108, 190, 255)
    KEY_COLOR: Color = (250, 220, 139)
    KEY_ICON_SIZE = (22, 10)
    KEY_ICON_MUTED: Color = (96, 104, 118)
    URGENT_SECONDS = 7.0
    URGENT_FLASH: Color = (255, 236, 236)
    MIN_BLINK_HZ = 1.5
    MAX_BLINK_HZ = 7.0

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False
        self._key_icon: pico2d.Image | None = None
        self._labels: dict[str, tuple[tuple[str, Color], pico2d.Image]] = {}
        self._blink_phase = 0.0
        self._blink_clock: float | None = None

    @staticmethod
    def awakening_timer(stage: Stage1) -> Timer | None:
        """Return the awakening countdown the player should watch, if any."""
        if stage.is_complete or getattr(stage, "failure_reason", None) is not None:
            return None
        if isinstance(stage, Stage3):
            if stage.can_record:
                return "예상 각성", stage.recorder.awakening_seconds
            if stage.echo_disarmed or stage.clone is None:
                return None
            if stage.clone.clone_state is CloneState.CHASE:
                return None
            return "각성까지", stage.clone.remaining_awakening_seconds
        if not isinstance(stage, Stage4):
            return None
        if getattr(stage, "echo_disarmed", False) or not getattr(stage, "recording_ready", True):
            return None
        if not stage.clones:
            return "예상 각성", stage.recorder.awakening_seconds
        # Echoes already replaying awaken on their own countdown, so the gauge
        # follows them; the next recording's prediction gets its own line.
        next_clone = min(stage.clones, key=lambda clone: clone.remaining_awakening_seconds)
        return "첫 각성까지", next_clone.remaining_awakening_seconds

    @staticmethod
    def next_prediction(stage: Stage1) -> float | None:
        """Prediction for the next recording while other echoes already replay."""
        if isinstance(stage, Stage4) and stage.clones and stage.can_record:
            return stage.recorder.awakening_seconds
        return None

    @staticmethod
    def key_text(stage: Stage1) -> str:
        key_total = len(stage.tile_map.key_locations)
        if key_total > 1:
            return f"열쇠 {len(stage.collected_keys)}/{key_total}"
        return "열쇠 획득" if stage.has_key else "열쇠 필요"

    @classmethod
    def urgency(cls, seconds: float) -> float:
        """0 above the 7-second mark, rising to 1 as the echo awakens."""
        if seconds > cls.URGENT_SECONDS:
            return 0.0
        return min(1.0, max(0.0, 1.0 - seconds / cls.URGENT_SECONDS))

    @classmethod
    def blink_hz(cls, seconds: float) -> float:
        """Blink speed for the gauge: 0 when calm, faster as time runs out."""
        if seconds > cls.URGENT_SECONDS:
            return 0.0
        return cls.MIN_BLINK_HZ + (cls.MAX_BLINK_HZ - cls.MIN_BLINK_HZ) * cls.urgency(seconds)

    def _advance_blink(self, seconds: float | None) -> float:
        """Accumulate blink phase so speeding up never makes the pulse jump."""
        now = time.perf_counter()
        elapsed = 0.0 if self._blink_clock is None else min(0.1, now - self._blink_clock)
        self._blink_clock = now
        if seconds is None or seconds > self.URGENT_SECONDS:
            self._blink_phase = 0.0
            return 0.0
        self._blink_phase = (self._blink_phase + elapsed * self.blink_hz(seconds)) % 1.0
        # 1 at the start of every cycle (so it lights up the moment it crosses 7s).
        return 0.5 + 0.5 * math.cos(2 * math.pi * self._blink_phase)

    @classmethod
    def _awakening_color(cls, seconds: float) -> Color:
        ratio = max(0.0, (seconds - MIN_AWAKENING_SECONDS) / (
            BASE_AWAKENING_SECONDS - MIN_AWAKENING_SECONDS
        ))
        red, green, blue = (
            round(urgent + (safe - urgent) * ratio)
            for urgent, safe in zip(cls.WARNING_COLOR, cls.REPLAY_COLOR)
        )
        return red, green, blue

    def draw(
        self, stage_number: int, stage: Stage1 | Stage2, width: int, height: int,
        *, document_nearby: bool = False,
    ) -> None:
        """Draw the key/awakening panel and any failure notice over the playfield."""
        if self._get_font() is None:
            return
        failure = getattr(stage, "failure_reason", None)
        if failure is not None:
            self._draw_failure(failure, width, height)
        notice = getattr(stage, "sequence_notice", None)
        if notice is not None and failure is None:
            self._draw_center_notice(notice, width, height)
        if stage.is_complete:
            return

        timer = self.awakening_timer(stage)
        prediction = self.next_prediction(stage)
        pulse = self._advance_blink(timer[1] if timer is not None else None)
        urgency = self.urgency(timer[1]) if timer is not None else 0.0
        panel_height = 46 + 34 * (timer is not None) + 30 * (prediction is not None)
        right = width - self.MARGIN
        left = right - self.PANEL_WIDTH
        top = height - self.MARGIN
        border = None
        if urgency > 0:
            border = self._mix(self.BORDER_COLOR, self.WARNING_COLOR, pulse * (0.4 + 0.6 * urgency))
        self._panel(left, top - panel_height, right, top, border)

        inner_left = left + self.PADDING
        inner_width = self.PANEL_WIDTH - 2 * self.PADDING
        y = top - 23
        key_color = self.KEY_COLOR if stage.has_key else self.MUTED_COLOR
        self._draw_key_icon(inner_left, y, stage.has_key)
        label_offset = self.KEY_ICON_SIZE[0] + 8
        self._draw_label(self._label("key", self.key_text(stage), key_color),
                         inner_left + label_offset, y, inner_width - label_offset)

        if timer is not None:
            label, seconds = timer
            color = self._awakening_color(seconds)
            y -= 30
            self._draw_label(self._label("timer", f"{label} {seconds:.1f}초", color),
                             inner_left, y, inner_width)
            ratio = seconds / BASE_AWAKENING_SECONDS
            if urgency > 0:
                self._draw_urgent_gauge(inner_left, y - 18, inner_width, ratio, color,
                                        urgency, pulse)
            else:
                self._draw_gauge(inner_left, y - 18, inner_width, ratio, color)
            y -= 4
        if prediction is not None:
            y -= 30
            self._draw_label(self._label("prediction", f"다음 기록 예상 {prediction:.1f}초",
                                         self._awakening_color(prediction)),
                             inner_left, y, inner_width)

    def _draw_key_icon(self, left: float, y: float, collected: bool) -> None:
        """Show the same golden key as the pickup, dimmed until every key is held."""
        if self._key_icon is None:
            self._key_icon = pico2d.load_image(str(LAB_OBJECTS_PATH))
        color = (255, 255, 255) if collected else self.KEY_ICON_MUTED
        sdl.SDL_SetTextureColorMod(self._key_icon.texture, *color)
        try:
            width, height = self.KEY_ICON_SIZE
            self._key_icon.clip_draw(*HUD_ICON_REGION, left + width / 2, y, width, height)
        finally:
            sdl.SDL_SetTextureColorMod(self._key_icon.texture, 255, 255, 255)

    def _draw_failure(self, reason: str, width: int, height: int) -> None:
        label = self._label("failure", f"{reason}  ·  잠시 후 다시 시작합니다", self.WARNING_COLOR)
        if label is None:
            return
        available = width - 2 * (self.PANEL_WIDTH + 2 * self.MARGIN)
        text_width = min(label.w, max(available, width // 2))
        left = (width - text_width) // 2
        y = height - self.MARGIN - 23
        self._panel(left - 18, y - 19, left + text_width + 18, y + 19)
        self._draw_label(label, left, y, text_width)

    def _draw_center_notice(self, text: str, width: int, height: int) -> None:
        label = self._label("notice", text, self.WARNING_COLOR)
        if label is None:
            return
        scale = 1.6
        text_width, text_height = round(label.w * scale), round(label.h * scale)
        left = (width - text_width) // 2
        y = height // 2
        self._panel(left - 26, y - text_height // 2 - 14, left + text_width + 26,
                    y + text_height // 2 + 14, self.WARNING_COLOR)
        label.draw(width / 2, y, text_width, text_height)

    def _panel(self, left: int, bottom: int, right: int, top: int,
               border: Color | None = None) -> None:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            pico2d.draw_rectangle(left, bottom, right, top, *self.PANEL_COLOR,
                                  self.PANEL_ALPHA, filled=True)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_NONE)
        pico2d.draw_rectangle(left, bottom, right, top, *(border or self.BORDER_COLOR))

    def draw_document(self, document: ClueDocument, width: int, height: int) -> None:
        if self._get_font() is None:
            return
        paper_width = min(width - 48, 508)
        paper_height = 168 + 25 * len(document.lines)
        left = (width - paper_width) // 2
        right = left + paper_width
        bottom = (height - paper_height) // 2
        top = bottom + paper_height
        ink = (47, 38, 32)
        muted_ink = (106, 78, 63)
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            pico2d.draw_rectangle(0, 0, width, height, 9, 11, 16, 200, filled=True)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_NONE)
        pico2d.draw_rectangle(left + 6, bottom - 7, right + 6, top - 7, 22, 17, 18, filled=True)
        pico2d.draw_rectangle(left, bottom, right, top, 237, 222, 184, filled=True)
        pico2d.draw_rectangle(left + 5, bottom + 5, right - 5, top - 5, 175, 150, 114)
        text_left = left + 30
        usable = paper_width - 60
        self._draw_label(self._label("document_header", document.header, muted_ink),
                         text_left, top - 29, usable)
        self._draw_label(self._label("document_title", document.title, ink),
                         text_left, top - 57, usable)
        pico2d.draw_rectangle(text_left, top - 76, right - 30, top - 75, 148, 110, 88, filled=True)
        for index, line in enumerate(document.lines):
            self._draw_label(self._label(f"document_line_{index}", line, ink),
                             text_left, top - 104 - index * 25, usable)
        self._draw_label(self._label("document_close", "F / Esc  문서 닫기", muted_ink),
                         text_left, bottom + 28, usable)

    @staticmethod
    def _width(label: pico2d.Image | None) -> int:
        return label.w if label is not None else 0

    @staticmethod
    def _draw_label(
        label: pico2d.Image | None, left: int, y: int, available: int | None = None,
    ) -> None:
        if label is None:
            return
        width = label.w if available is None else min(label.w, available)
        if width > 0:
            label.draw(left + width / 2, y, width, label.h * width / label.w)

    @staticmethod
    def _mix(a: Color, b: Color, amount: float) -> Color:
        amount = min(1.0, max(0.0, amount))
        return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))

    def _draw_urgent_gauge(self, x: int, y: int, width: int, ratio: float, color: Color,
                           urgency: float, pulse: float) -> None:
        """Thicker gauge that flashes between dim red and near-white as time runs out."""
        thickness = 3 + round(3 * urgency)
        bottom = y + 1 - thickness // 2
        fill = round(width * min(1.0, max(0.0, ratio)))
        dim = self._mix(color, (70, 18, 24), 0.75)
        bright = self._mix(color, self.URGENT_FLASH, 0.35 + 0.45 * urgency)
        bar = self._mix(dim, bright, pulse)
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            # Red halo around the whole track grows with urgency, peaking on each flash.
            glow = round(150 * urgency * pulse)
            if glow > 0:
                pad = 2 + round(2 * urgency)
                pico2d.draw_rectangle(x - pad, bottom - pad, x + width + pad,
                                      bottom + thickness + pad, *self.WARNING_COLOR, glow,
                                      filled=True)
        finally:
            sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, pico2d.SDL_BLENDMODE_NONE)
        pico2d.draw_rectangle(x, bottom, x + width, bottom + thickness, 46, 24, 32, filled=True)
        if fill > 0:
            pico2d.draw_rectangle(x, bottom, x + fill, bottom + thickness, *bar, filled=True)

    @staticmethod
    def _draw_gauge(x: int, y: int, width: int, ratio: float, color: Color) -> None:
        pico2d.draw_rectangle(x, y, x + width, y + 3, 46, 61, 86, filled=True)
        fill = round(width * min(1.0, max(0.0, ratio)))
        if fill > 0:
            pico2d.draw_rectangle(x, y, x + fill, y + 3, *color, filled=True)

    def _label(self, slot: str, text: str, color: Color) -> pico2d.Image | None:
        """Rebuild a label texture only when its displayed content changes."""
        key = (text, color)
        cached = self._labels.get(slot)
        if cached is not None and cached[0] == key:
            return cached[1]
        surface = sdl.TTF_RenderUTF8_Blended(
            self._font.font, text.encode("utf-8"), sdl.SDL_Color(*color, 255)
        )
        if not surface:
            return None
        try:
            texture = sdl.SDL_CreateTextureFromSurface(sdl.renderer, surface)
        finally:
            sdl.SDL_FreeSurface(surface)
        if not texture:
            return None
        image = pico2d.Image(texture)
        self._labels[slot] = key, image
        return image

    def _get_font(self) -> pico2d.Font | None:
        if self._font_loaded:
            return self._font
        self._font_loaded = True
        windows_font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
        for candidate in (str(windows_font), "malgun.ttf", "arial.ttf"):
            try:
                self._font = pico2d.load_font(candidate, self.FONT_SIZE)
                break
            except OSError:
                continue
        return self._font

    def close(self) -> None:
        """Release HUD textures and the font while SDL is still active."""
        self._labels.clear()
        if self._font is not None:
            sdl.TTF_CloseFont(self._font.font)
            self._font = None
        self._font_loaded = False
