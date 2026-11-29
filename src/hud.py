"""Show the current floor, interaction, and the transferable motion pattern."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from device_task_panel import draw_device_task_panel
from entities.player import Player
from stages.motion_stage import DeviceWork, MotionStage
from systems.motion import MotionPattern

Color = tuple[int, int, int]


class Hud:
    HEIGHT = 62
    FONT_SIZE = 17
    PADDING = 16
    TITLE_COLOR: Color = (235, 242, 255)
    TEXT_COLOR: Color = (201, 213, 229)
    MUTED_COLOR: Color = (159, 178, 202)
    CLEAR_COLOR: Color = (125, 234, 169)
    WARNING_COLOR: Color = (255, 131, 126)

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False
        self._labels: dict[str, tuple[tuple[str, Color], pico2d.Image]] = {}

    def draw(self, number: int, stage: MotionStage, player: Player, width: int, height: int,
             *, final_stage: bool = False) -> None:
        base = height - self.HEIGHT
        pico2d.draw_rectangle(0, base, width, height, 13, 18, 29, filled=True)
        pico2d.draw_rectangle(0, base, width, base, 63, 80, 108, filled=True)
        if self._get_font() is None:
            return
        right = width - self.PADDING
        location = f"{stage.floor + 1}층"
        if stage.in_transit and stage.visible_lift_room() != (stage.floor, 1.0):
            location = "승강로"
        title = f"STAGE {number} · {stage.name} · {location}"
        color = self.TITLE_COLOR
        hint = stage.control_hint(player)
        if stage.is_complete:
            title, color = f"STAGE {number} CLEAR · {stage.name}", self.CLEAR_COLOR
            hint = "스테이지 1~3 완료 · Esc 종료" if final_stage else "다음 스테이지로 이동합니다"
        elif stage.failure_reason is not None:
            color = self.WARNING_COLOR

        carried = self._label("slot", f"패턴 · {stage.carried_name}", self.MUTED_COLOR)
        slot_left = right - self._width(carried)
        self._draw_label(carried, slot_left, base + 43)
        chart = stage.preview_pattern(player) if not stage.is_complete else None
        title_right = slot_left - self.PADDING
        if chart is not None:
            title_right -= 112
            self._draw_chart(chart, title_right, base + 34)
        self._draw_label(self._label("title", title, color), self.PADDING, base + 43,
                         title_right - self.PADDING)
        restart = self._label("restart", "R  재시작", self.MUTED_COLOR)
        hint_right = right - self._width(restart)
        self._draw_label(restart, hint_right, base + 17)
        self._draw_label(self._label("hint", hint, self.TEXT_COLOR), self.PADDING, base + 17,
                         hint_right - 2 * self.PADDING)

    @staticmethod
    def _draw_chart(pattern: MotionPattern, x: int, y: int) -> None:
        total = sum(step.travel_ticks + step.hold_ticks for step in pattern.steps)
        previous = pattern.steps[-1].target
        elapsed = 0
        pico2d.draw_rectangle(x, y - 3, x + 96, y + 18, 49, 68, 83)
        for step in pattern.steps:
            interval = max(1, step.travel_ticks // 16)
            for tick in range(0, step.travel_ticks, interval):
                ratio = tick / step.travel_ticks
                px = x + round(96 * (elapsed + tick) / total)
                py = y + round(15 * (previous + (step.target - previous) * ratio))
                pico2d.draw_rectangle(px, py, px + 2, py + 1, 113, 161, 177, filled=True)
            elapsed += step.travel_ticks
            start = x + round(96 * elapsed / total)
            end = x + round(96 * (elapsed + step.hold_ticks) / total)
            py = y + round(15 * step.target)
            if end > start:
                pico2d.draw_rectangle(start, py, end, py + 2, 125, 234, 169, filled=True)
            elapsed += step.hold_ticks
            previous = step.target

    def draw_task(self, work: DeviceWork, width: int, height: int) -> None:
        if self._get_font() is not None:
            draw_device_task_panel(work, width, height, self._draw_task_text)

    def _draw_task_text(self, slot: str, text: str, x: float, y: float, available: float,
                        color: Color, scale: float) -> None:
        label = self._label(f"task-{slot}", text, color)
        if label is not None:
            width = min(label.w * scale, available)
            if width > 0:
                label.draw(x + width / 2, y, width, label.h * width / label.w)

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
