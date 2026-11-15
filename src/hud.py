"""On-screen stage instructions and round status."""

from __future__ import annotations

import os
from pathlib import Path

import pico2d

from stages.stage1 import Stage1
from stages.stage2 import Stage2, Stage2Phase

Color = tuple[int, int, int]


class Hud:
    """Draw a compact instruction panel in the top-left corner."""

    FONT_SIZE = 17
    LINE_HEIGHT = 22
    PADDING = 14
    TITLE_COLOR: Color = (235, 242, 255)
    TEXT_COLOR: Color = (190, 205, 225)
    CLEAR_COLOR: Color = (120, 235, 160)

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False

    @classmethod
    def status_lines(
        cls, stage_number: int, stage: Stage1 | Stage2
    ) -> list[tuple[str, Color]]:
        """Return the current instruction lines without touching graphics."""
        if isinstance(stage, Stage2):
            clones = f"분신 {len(stage.clones)}/{stage.MAX_CLONES}"
            if stage.is_complete:
                return [
                    ("STAGE 2 CLEAR", cls.CLEAR_COLOR),
                    ("R: 스테이지 재시작", cls.TEXT_COLOR),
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
        panel_width = min(660, viewport_width - 24)
        panel_height = (
            self.PADDING * 2 + self.LINE_HEIGHT * (len(lines) - 1)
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
