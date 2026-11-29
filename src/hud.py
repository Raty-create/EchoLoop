"""Stage status and context-sensitive guidance in a dedicated top bar."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from clue_document import ClueDocument
from entities.clone import CloneState
from stages.motion_stage import MotionStage
from stages.stage1 import Stage1
from stages.stage2 import Stage2, Stage2Phase
from stages.stage3 import Stage3
from stages.stage4 import Stage4
from stages.stage5 import Stage5
from stages.stage6 import Stage6
from systems.input_recorder import BASE_AWAKENING_SECONDS, MIN_AWAKENING_SECONDS

Color = tuple[int, int, int]


@dataclass(frozen=True)
class HudStatus:
    title: str
    hint: str
    color: Color
    timer: tuple[str, float] | None = None


class Hud:
    """Keep objectives and controls within two lines above the playfield."""

    HEIGHT = 62
    FONT_SIZE = 17
    PADDING = 16
    TIMER_WIDTH = 128
    TITLE_COLOR: Color = (235, 242, 255)
    TEXT_COLOR: Color = (201, 213, 229)
    MUTED_COLOR: Color = (159, 178, 202)
    CLEAR_COLOR: Color = (125, 234, 169)
    WARNING_COLOR: Color = (255, 131, 126)
    REPLAY_COLOR: Color = (108, 190, 255)
    KEY_COLOR: Color = (250, 220, 139)
    RECORDING_HINT = "어디서든 Enter로 기록 종료  ·  Space로 스위치"

    def __init__(self) -> None:
        self._font: pico2d.Font | None = None
        self._font_loaded = False
        self._labels: dict[str, tuple[tuple[str, Color], pico2d.Image]] = {}

    @classmethod
    def status(cls, stage_number: int, stage: Stage1 | Stage2) -> HudStatus:
        title = f"STAGE {stage_number}"
        if stage.is_complete:
            hint = "연구소 탈출 성공  ·  Esc 종료" if isinstance(stage, Stage6) else (
                f"스테이지 {stage_number + 1}로 이동합니다"
            )
            return HudStatus(f"{title} CLEAR", hint, cls.CLEAR_COLOR)
        if isinstance(stage, Stage3):
            return cls._stage3_status(title, stage)
        if isinstance(stage, Stage4):
            return cls._stage4_status(title, stage)
        if isinstance(stage, Stage2):
            if stage.phase is Stage2Phase.RECORDING:
                return HudStatus(
                    f"{title}  ·  기록 라운드 {stage.round_number}",
                    cls.RECORDING_HINT,
                    cls.REPLAY_COLOR,
                )
            if not stage.door_open and stage.clones[0].replay_finished:
                hint = "문이 막히면 R로 다시 기록하세요"
            elif not stage.door_open:
                hint = "분신이 스위치에 도착하면 문이 열립니다"
            else:
                hint = "열린 문을 지나 출구로 이동하세요" if stage.has_key else "열쇠를 먼저 얻으세요"
            return HudStatus(f"{title}  ·  재생 라운드 {stage.round_number}", hint, cls.REPLAY_COLOR)

        hint = "열린 출구로 이동하세요" if stage.has_key else "방향키로 이동해 열쇠를 찾으세요"
        return HudStatus(title, hint, cls.TITLE_COLOR)

    @classmethod
    def _stage4_status(cls, title: str, stage: Stage4) -> HudStatus:
        if stage.failure_reason is not None:
            return HudStatus(f"{title}  ·  실패", stage.failure_reason, cls.WARNING_COLOR)
        count = len(stage.clones)
        if stage.can_record:
            hint = f"{count + 1}번째 스위치에서 Space를 누른 채 Enter로 저장하세요"
            label = f"기록 {count + 1}/{stage.MAX_CLONES}"
        else:
            hint = "분신들이 길을 열면 열쇠를 챙겨 출구로 이동하세요"
            label = f"재생 {count}/{stage.MAX_CLONES}"
        if stage.toggle_switches:
            if not count:
                hint = "토글은 Space 한 번  ·  압력판은 Space를 누른 채 Enter로 기록"
            elif stage.can_record:
                hint = "분신이 길을 열면 열쇠와 출구로  ·  Enter로 추가 기록"
        if isinstance(stage, Stage5) and stage.sequence is not None:
            if not stage.sequence.is_complete:
                if stage.sequence.rejected:
                    hint = "순서가 틀려 초기화됐습니다  ·  책상 위 문서를 다시 확인하세요"
                else:
                    entered = len(stage.sequence.entered)
                    total = len(stage.sequence_tiles)
                    hint = f"발판 {entered}/{total}  ·  책상에서 F로 단서 읽기  ·  Space로 입력"
                if not stage.recording_ready:
                    return HudStatus(f"{title}  ·  순서 회로", hint, cls.TITLE_COLOR)
            elif not stage.recording_ready:
                return HudStatus(f"{title}  ·  장벽 개방",
                                 "첫 장벽 너머 기록 발판으로 이동하세요", cls.CLEAR_COLOR)
            elif not count:
                hint = "장벽 개방  ·  건너편 압력판에서 Space를 누른 채 Enter"
            elif count == 1:
                hint = "남은 압력판에서 Space를 누른 채 Enter"
            else:
                label = f"재생 {count}"
                hint = "분신이 연 통로로 이동해 열쇠와 출구를 찾으세요"
        if isinstance(stage, Stage6):
            if stage.has_key:
                if stage.echo_disarmed:
                    return HudStatus(f"{title}  ·  출구 개방", "남은 분신을 피해 출구로 이동하세요",
                                     cls.CLEAR_COLOR)
                if not stage.clones:
                    return HudStatus(f"{title}  ·  출구 잠김", "R로 재시작해 각성 분신을 유인하세요",
                                     cls.WARNING_COLOR)
                hint = "열쇠가 장벽을 열어 둡니다. 가시를 우회해 각성 분신을 유인하세요"
                label = "함정 유도"
            elif stage.route_transferred:
                hint = "전원 전환 완료  ·  C로 마지막 문을 열 수 있습니다"
            elif stage.router_feedback is not None:
                hint = stage.router_feedback
            elif stage.linked_pressure_count < len(stage.linked_plates):
                hint = f"연동 압력판 {stage.linked_pressure_count}/2  ·  A와 B에서 동시에 Space"
            else:
                hint = "연동 2/2  ·  장벽 너머 책상에서 전원 전환 절차를 확인하세요"
        elif stage.has_key:
            hint = "열쇠를 모두 모았습니다  ·  출구로 이동하세요"
        if any(clone.clone_state is CloneState.CHASE for clone in stage.clones):
            return HudStatus(f"{title}  ·  추격 중", hint, cls.WARNING_COLOR)
        if not stage.clones or (stage.can_record and isinstance(stage, Stage5)):
            color = (cls.WARNING_COLOR if any(clone.clone_state is CloneState.WARNING
                                             for clone in stage.clones) else cls.REPLAY_COLOR)
            return HudStatus(f"{title}  ·  {label}", hint, color,
                             ("예상 각성", stage.recorder.awakening_seconds))
        next_clone = min(stage.clones, key=lambda clone: clone.remaining_awakening_seconds)
        color = cls.WARNING_COLOR if next_clone.clone_state is CloneState.WARNING else cls.REPLAY_COLOR
        return HudStatus(f"{title}  ·  {label}", hint, color,
                         ("첫 각성까지", next_clone.remaining_awakening_seconds))

    @classmethod
    def _stage3_status(cls, title: str, stage: Stage3) -> HudStatus:
        if stage.failure_reason is not None:
            return HudStatus(f"{title}  ·  실패", stage.failure_reason, cls.WARNING_COLOR)
        if stage.can_record:
            hint = "냉각실 열쇠 위치를 확인하고 스위치까지의 경로를 기록하세요"
            if len(stage.tile_map.key_locations) == 1:
                hint = cls.RECORDING_HINT
            return HudStatus(
                f"{title}  ·  기록",
                hint,
                cls.REPLAY_COLOR,
                ("예상 각성", stage.recorder.awakening_seconds),
            )
        if stage.echo_disarmed:
            return HudStatus(
                f"{title}  ·  분신 소멸",
                "냉각 통로를 따라 출구로 이동하세요" if stage.has_key else "남은 열쇠를 찾으세요",
                cls.CLEAR_COLOR,
            )

        clone = stage.clone
        assert clone is not None
        if stage.has_key:
            hint = "가시를 돌아 반대편의 같은 줄에서 분신을 기다리세요"
        elif not stage.door_open and (clone.replay_finished or clone.clone_state is CloneState.CHASE):
            hint = "열쇠가 필요합니다. 문이 막히면 R로 다시 기록하세요"
        elif len(stage.tile_map.key_locations) > 1 and not stage.collected_keys:
            hint = "장벽을 넘기 전에 아래쪽 냉각실 열쇠를 챙기세요"
        else:
            hint = "분신이 문을 열면 안쪽의 열쇠를 얻으세요"
        if clone.clone_state is CloneState.CHASE:
            return HudStatus(f"{title}  ·  추격 중", hint, cls.WARNING_COLOR)
        warning = clone.clone_state is CloneState.WARNING
        phase = "각성 임박" if warning else "재생"
        color = cls.WARNING_COLOR if warning else cls.REPLAY_COLOR
        return HudStatus(
            f"{title}  ·  {phase}", hint, color,
            ("각성까지", clone.remaining_awakening_seconds),
        )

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
        *, document_nearby: bool = False, motion_hint: str | None = None,
    ) -> None:
        """Draw the HUD inside the top inset."""
        base = height - self.HEIGHT
        pico2d.draw_rectangle(0, base, width, height, 13, 18, 29, filled=True)
        pico2d.draw_rectangle(0, base, width, base, 63, 80, 108, filled=True)

        if self._get_font() is None:
            return
        status = self.status(stage_number, stage)
        right = width - self.PADDING
        top_line, bottom_line = base + 43, base + 17

        key_text = "열쇠 획득" if stage.has_key else "열쇠 필요"
        key_total = len(stage.tile_map.key_locations)
        if key_total > 1:
            key_text = f"열쇠 {len(stage.collected_keys)}/{key_total}"
        if isinstance(stage, MotionStage):
            status = HudStatus(f"{stage.name} · {stage.floor + 1}층", motion_hint or stage.hint, self.TITLE_COLOR)
            key_text = f"패턴 · {stage.carried_name}"
        key_color = self.KEY_COLOR if stage.has_key else self.MUTED_COLOR
        key = self._label("key", key_text, key_color)
        key_left = right - self._width(key)
        self._draw_label(key, key_left, top_line)

        title_right = key_left - self.PADDING
        if status.timer is not None:
            label, seconds = status.timer
            color = self._awakening_color(seconds)
            timer = self._label("timer", f"{label} {seconds:.1f}초", color)
            timer_left = title_right - self.TIMER_WIDTH
            self._draw_label(timer, timer_left, top_line, self.TIMER_WIDTH)
            self._draw_gauge(timer_left, base + 28, self.TIMER_WIDTH,
                             seconds / BASE_AWAKENING_SECONDS, color)
            title_right = timer_left - self.PADDING

        title = self._label("title", status.title, status.color)
        self._draw_label(title, self.PADDING, top_line, title_right - self.PADDING)

        restart_text = (
            "자동 재시작"
            if isinstance(stage, (Stage3, Stage4)) and stage.failure_reason is not None
            else "R  재시작"
        )
        restart = self._label("restart", restart_text, self.MUTED_COLOR)
        restart_left = right - self._width(restart)
        self._draw_label(restart, restart_left, bottom_line)
        hint = self._label("hint", "F  책상 위 문서 읽기" if document_nearby else status.hint,
                           self.KEY_COLOR if document_nearby else self.TEXT_COLOR)
        self._draw_label(hint, self.PADDING, bottom_line, restart_left - 2 * self.PADDING)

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
        self._draw_label(self._label("document_header", "연구 시설 내부 기록", muted_ink),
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
    def _draw_gauge(x: int, y: int, width: int, ratio: float, color: Color) -> None:
        pico2d.draw_rectangle(x, y, x + width, y + 2, 46, 61, 86, filled=True)
        fill = round(width * ratio)
        if fill > 0:
            pico2d.draw_rectangle(x, y, x + fill, y + 2, *color, filled=True)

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
