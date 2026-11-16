"""On-screen stage instructions and round status."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d

from entities.clone import CloneState
from stages.stage1 import Stage1
from stages.stage2 import Stage2, Stage2Phase
from stages.stage3 import Stage3
from systems.input_recorder import BASE_AWAKENING_SECONDS, MIN_AWAKENING_SECONDS

Color = tuple[int, int, int]


class Hud:
    """Draw a compact instruction panel in the top-left corner."""

    FONT_SIZE = 17
    LINE_HEIGHT = 22
    PADDING = 14
    TITLE_COLOR: Color = (235, 242, 255)
    TEXT_COLOR: Color = (190, 205, 225)
    CLEAR_COLOR: Color = (120, 235, 160)
    WARNING_COLOR: Color = (255, 112, 108)
    REPLAY_COLOR: Color = (84, 173, 255)

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False

    @classmethod
    def status_lines(
        cls, stage_number: int, stage: Stage1 | Stage2
    ) -> list[tuple[str, Color]]:
        """Return the current instruction lines without touching graphics."""
        if isinstance(stage, Stage3):
            if stage.is_complete:
                return [
                    ("STAGE 3 CLEAR", cls.CLEAR_COLOR),
                    ("R: 스테이지 재시작", cls.TEXT_COLOR),
                ]
            if stage.failure_reason is not None:
                return [
                    ("STAGE 3 · 실패", cls.WARNING_COLOR),
                    (stage.failure_reason, cls.TEXT_COLOR),
                    ("잠시 후 처음 라운드부터 재시작합니다", cls.TEXT_COLOR),
                ]
            if stage.can_record:
                seconds = stage.recorder.awakening_seconds
                return [
                    ("STAGE 3 · 기록 라운드", cls.TITLE_COLOR),
                    ("벽을 돌아 스위치까지 이동하세요", cls.TEXT_COLOR),
                    ("Space를 누른 채 Enter: 기록 종료   R: 재시작", cls.TEXT_COLOR),
                    (f"예상 각성 {seconds:.1f}초", cls._awakening_color(seconds)),
                ]
            if stage.echo_disarmed:
                return [
                    ("STAGE 3 · 분신 소멸", cls.TITLE_COLOR),
                    ("오른쪽 벽 아래를 돌아 출구로 이동하세요   R: 재시작", cls.TEXT_COLOR),
                ]
            clone = stage.clone
            if clone.clone_state is CloneState.CHASE:
                state_line = ("각성 · 분신이 추격 중입니다", cls.WARNING_COLOR)
            elif clone.clone_state is CloneState.WARNING:
                state_line = ("각성 임박", cls.WARNING_COLOR)
            else:
                state_line = (f"각성까지 {clone.remaining_awakening_seconds:.1f}초", cls.REPLAY_COLOR)
            objective = (
                "가시를 돌아 반대편의 같은 줄에서 분신을 기다리세요"
                if stage.has_key
                else "분신이 스위치를 누르는 동안 문을 지나 열쇠를 얻으세요"
            )
            return [
                ("STAGE 3 · 재생 라운드", cls.TITLE_COLOR),
                (objective, cls.TEXT_COLOR),
                state_line,
                ("R: 재시작", cls.TEXT_COLOR),
            ]

        if isinstance(stage, Stage2):
            clones = f"분신 {len(stage.clones)}/{stage.MAX_CLONES}"
            if stage.is_complete:
                return [
                    ("STAGE 2 CLEAR", cls.CLEAR_COLOR),
                    ("스테이지 3으로 이동합니다", cls.TEXT_COLOR),
                ]
            if stage.phase is Stage2Phase.RECORDING:
                return [
                    (f"STAGE 2 · 기록 라운드 {stage.round_number}", cls.TITLE_COLOR),
                    ("방향키: 이동   Space: 스위치 누르기", cls.TEXT_COLOR),
                    ("스위치를 누른 채 Enter: 기록 종료", cls.TEXT_COLOR),
                    (f"{clones}   R: 재시작", cls.TEXT_COLOR),
                ]
            return [
                (f"STAGE 2 · 재생 라운드 {stage.round_number}", cls.TITLE_COLOR),
                ("분신이 스위치를 누르는 동안 문을 통과하세요", cls.TEXT_COLOR),
                (f"{clones}   R: 재시작", cls.TEXT_COLOR),
            ]

        if stage.is_complete:
            return [
                ("STAGE 1 CLEAR", cls.CLEAR_COLOR),
                ("스테이지 2로 이동합니다", cls.TEXT_COLOR),
            ]
        return [
            (f"STAGE {stage_number}", cls.TITLE_COLOR),
            ("방향키: 이동   열쇠를 얻고 출구로 이동", cls.TEXT_COLOR),
            ("R: 스테이지 재시작", cls.TEXT_COLOR),
        ]

    @classmethod
    def _awakening_color(cls, seconds: float) -> Color:
        ratio = (
            (seconds - MIN_AWAKENING_SECONDS)
            / (BASE_AWAKENING_SECONDS - MIN_AWAKENING_SECONDS)
        )
        red, green, blue = (
            round(urgent + (safe - urgent) * ratio)
            for urgent, safe in zip(cls.WARNING_COLOR, cls.REPLAY_COLOR)
        )
        return red, green, blue

    def draw(
        self,
        stage_number: int,
        stage: Stage1 | Stage2,
        viewport_width: int,
        viewport_height: int,
    ) -> None:
        """Draw the instruction panel for the active stage."""
        font = self._get_font()
        if font is None:
            return

        lines = self.status_lines(stage_number, stage)
        show_gauge = isinstance(stage, Stage3) and stage.can_record
        panel_width = min(660, viewport_width - 24)
        panel_height = (
            self.PADDING * 2 + self.LINE_HEIGHT * (len(lines) - 1) + (16 if show_gauge else 0)
        )
        left = 12
        right = left + panel_width
        top = viewport_height - 12
        bottom = top - panel_height

        pico2d.draw_rectangle(
            left, bottom, right, top, 8, 12, 20, 255, filled=True
        )
        pico2d.draw_rectangle(
            left, bottom, right, top, 70, 100, 140, 255, filled=False
        )

        text_y = top - self.PADDING
        for text, color in lines:
            font.draw(left + self.PADDING, int(text_y), text, color)
            text_y -= self.LINE_HEIGHT

        if show_gauge:
            self._draw_awakening_gauge(stage.recorder.awakening_seconds, left, bottom)

    def _draw_awakening_gauge(self, seconds: float, left: int, bottom: int) -> None:
        x = left + self.PADDING
        y = bottom + 5
        width = 180
        pico2d.draw_rectangle(x, y, x + width, y + 7, 38, 53, 74, 255, filled=True)
        filled_width = round(width * seconds / BASE_AWAKENING_SECONDS)
        color = self._awakening_color(seconds)
        pico2d.draw_rectangle(x, y, x + filled_width, y + 7, *color, 255, filled=True)

    def _get_font(self) -> pico2d.Font | None:
        if self._font_loaded:
            return self._font
        self._font_loaded = True

        windows_font = (
            Path(os.environ.get("WINDIR", "C:/Windows"))
            / "Fonts"
            / "malgun.ttf"
        )
        candidates = (str(windows_font), "malgun.ttf", "arial.ttf")
        for candidate in candidates:
            try:
                self._font = pico2d.load_font(candidate, self.FONT_SIZE)
                break
            except (IOError, OSError):
                continue
        return self._font
