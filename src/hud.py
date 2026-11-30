"""Show the current floor, interaction, and the transferable motion pattern."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from device_task_panel import draw_device_task_panel
from entities.clone import CloneState
from stage_guidance import Objective
from stages.motion_stage import DeviceWork, MotionStage
from systems.motion import LOGIC_FPS

Color = tuple[int, int, int]


class Hud:
    HEIGHT = 83
    FONT_SIZE = 17
    PADDING = 16
    TEXT_COLOR: Color = (201, 213, 229)
    MUTED_COLOR: Color = (159, 178, 202)
    CLEAR_COLOR: Color = (125, 234, 169)
    WARNING_COLOR: Color = (255, 131, 126)

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False
        self._labels: dict[str, tuple[tuple[str, Color], pico2d.Image]] = {}

    def draw(self, number: int, stage: MotionStage, objective: Objective, width: int, height: int,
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
        title = f"{number} · {stage.name} · {location} · 라운드 {stage.echo.round_number}"
        color = self.CLEAR_COLOR
        goal, hint = objective.title, objective.detail
        if stage.is_complete:
            goal = f"{stage.name} 탈출 성공"
            hint = "스테이지 1~3 완료 · Esc 종료" if final_stage else "다음 스테이지로 이동합니다"
        elif stage.failure_reason is not None:
            color = self.WARNING_COLOR

        carried_name = stage.motion.carried.name if stage.motion.carried is not None else "없음"
        carried = self._label("slot", f"휴대 중인 움직임 · {carried_name}", self.MUTED_COLOR)
        slot_left = right - self._width(carried)
        self._draw_label(carried, slot_left, base + 65)
        clone = stage.echo.clone
        echo_status = None
        if clone is not None:
            echo_status = ("분신 각성 · Backspace 제거" if clone.clone_state is CloneState.CHASE else
                           f"분신 각성까지 {clone.remaining_awakening_seconds:.1f}초")
        elif stage.echo.recorder.frame_count:
            elapsed = stage.echo.recorder.frame_count / LOGIC_FPS
            echo_status = f"기록 {elapsed:.1f}초 · Space+Enter"
        if echo_status is not None:
            danger = clone is not None and clone.clone_state is not CloneState.REPLAY
            status = self._label("echo", echo_status, self.WARNING_COLOR if danger else (134, 212, 240))
            slot_left -= self._width(status) + self.PADDING
            self._draw_label(status, slot_left, base + 65)
        self._draw_label(self._label("title", title, self.MUTED_COLOR), self.PADDING, base + 65,
                         slot_left - 2 * self.PADDING)
        self._draw_label(self._label("goal", goal, color), self.PADDING, base + 42, width - 2 * self.PADDING)
        restart = self._label("restart", "R  재시작", self.MUTED_COLOR)
        hint_right = right - self._width(restart)
        self._draw_label(restart, hint_right, base + 17)
        self._draw_label(self._label("hint", hint, self.TEXT_COLOR), self.PADDING, base + 17,
                         hint_right - 2 * self.PADDING)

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
