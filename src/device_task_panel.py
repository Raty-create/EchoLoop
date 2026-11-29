"""Screen-space instruments for the eight device workstations."""

from __future__ import annotations

from collections.abc import Callable
from math import sin, tau
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from systems.device_tasks import DeviceTask
from systems.motion import LOGIC_FPS

if TYPE_CHECKING:
    from stages.motion_stage import DeviceWork

Color = tuple[int, int, int]
Text = Callable[[str, str, float, float, float, Color, float], None]
TEXT = (232, 239, 243)
MUTED = (155, 176, 188)
LINE = (72, 96, 109)
SURFACE = (23, 35, 46)
PANEL = (32, 46, 58)
DARK = (12, 22, 32)


class Panel:
    def __init__(self, width: int, height: int, color: Color, text: Text) -> None:
        self.width = min(width - 32, 640)
        self.x = (width - self.width) // 2
        self.y = (height - 422) // 2
        self.color, self.text = color, text

    def box(self, x: float, y: float, w: float, h: float, color: Color, *, fill: bool = True) -> None:
        pico2d.draw_rectangle(self.x + x, self.y + y, self.x + x + w, self.y + y + h, *color, filled=fill)

    def line(self, x: float, y: float, end_x: float, end_y: float, color: Color) -> None:
        pico2d.draw_line(self.x + x, self.y + y, self.x + end_x, self.y + end_y, *color)

    def label(self, slot: str, text: str, x: float, y: float, width: float,
              color: Color = TEXT, scale: float = 1.0) -> None:
        self.text(slot, text, self.x + x, self.y + y, width, color, scale)


def _scan(p: Panel, job: DeviceTask) -> None:
    x0, x1 = 58, p.width - 58
    pitch = (x1 - x0) / job.SCAN_LAST_SLOT
    p.box(x0 - 16, 145, x1 - x0 + 32, 52, PANEL)
    p.line(x0, 171, x1, 171, LINE)
    for slot in range(job.SCAN_LAST_SLOT + 1):
        x = x0 + slot * pitch
        p.box(x - 2, 151, 4, 38, LINE)
    for step, slot in enumerate(job.spec.target):
        x = x0 + slot * pitch
        color = p.color if step <= job.progress else MUTED
        p.box(x - 6, 159, 12, 24, color)
        p.label(f"scan-{step}", "✓" if step < job.progress else str(step + 1), x - 5, 212, 20, color)
    head = x0 + job.selected * pitch
    p.box(head - 11, 140, 22, 62, p.color, fill=False)
    p.box(head - 13, 135, 26, 4, p.color)
    p.label("scan-count", f"기록  {job.progress} / {len(job.spec.target)}", 48, 113, 155, MUTED)


def _interlock(p: Panel, job: DeviceTask) -> None:
    p.line(p.width / 6, 230, p.width * 5 / 6, 230, p.color)
    names = ("상부 센서", "시험 회로", "하부 센서")
    for i, (name, enabled) in enumerate(zip(names, job.values)):
        x = (i + 0.5) * p.width / 3
        p.line(x, 230, x, 183, p.color)
        color = p.color if enabled else MUTED
        p.box(x - 18, 154, 36, 30, PANEL)
        p.box(x - 13, 174 if enabled else 158, 26, 6, color)
        p.box(x - 23, 150, 46, 38, p.color if i == job.selected else LINE, fill=False)
        p.line(x, 150, x, 138, color if enabled else LINE)
        p.label(f"switch-name-{i}", name, x - 34, 124, 77)
        p.label(f"switch-state-{i}", "켜짐" if enabled else "꺼짐", x - 16, 103, 48, color)


def _rail(p: Panel, job: DeviceTask) -> None:
    stations = (("폐기함", "검수대", "보존고"), ("입구", "반송대", "승강장"))
    for i, destinations in enumerate(stations):
        x = 45 + i * (p.width - 42) / 2
        span = (p.width - 110) / 2
        label_x = x + span * 0.55
        p.label(f"rail-head-{i}", "검수 분기" if i == 0 else "출고 분기", x + 1, 233, span, p.color)
        p.box(x, 113, span, 104, p.color if i == job.selected else LINE, fill=False)
        for j, entry in enumerate(destinations):
            y = 130 + j * 33
            color = p.color if j == job.values[i] else LINE
            p.line(x + 12, 166, label_x - 8, y, color)
            p.box(label_x - 10, y - 3, 5, 6, color)
            p.label(f"rail-dest-{i}-{j}", entry, label_x, y, span * 0.40, color if j == job.values[i] else MUTED)


def _balance(p: Panel, job: DeviceTask) -> None:
    center = p.width / 2
    pivot = 147
    tilt = (job.values[1] - job.values[0]) * 3
    p.line(center - 148, pivot + tilt, center + 148, pivot - tilt, p.color)
    p.box(center - 4, 111, 8, 38, LINE)
    p.box(center - 37, 107, 74, 6, LINE)
    for i, count in enumerate(job.values):
        x, y = (center - 134, pivot + tilt) if i == 0 else (center + 134, pivot - tilt)
        p.box(x - 32, y, 64, 4, p.color)
        for block in range(count):
            p.box(x - 22, y + 5 + block * 8, 44, 6, (83, 136, 165))
        p.label(f"load-{i}", f"{'좌측' if i == 0 else '우측'}  {count}", x - 27, 233, 80, TEXT)


def _pump(p: Panel, job: DeviceTask) -> None:
    x, span = 65, p.width - 130
    p.box(x, 164, span, 24, PANEL)
    left, right = job.PUMP_WINDOW
    p.box(x + span * left, 165, span * (right - left), 22, (47, 119, 101))
    p.line(x + span * left, 162, x + span * left, 190, p.color)
    p.line(x + span * right, 162, x + span * right, 190, p.color)
    needle = x + span * job.pump_phase
    p.box(needle - 2, 158, 4, 36, TEXT)
    p.label("pump-count", "압력 기록", x, 121, 120, MUTED)
    for i in range(job.PUMP_PULSES):
        p.box(x + 94 + i * 26, 114, 15, 14, p.color if i < job.progress else LINE)


def _wave(p: Panel, job: DeviceTask) -> None:
    x, span = 45, p.width - 90
    p.box(x, 145, span, 95, DARK)
    for i in range(1, 6):
        p.line(x + span * i / 6, 146, x + span * i / 6, 239, PANEL)
    p.line(x, 192, x + span, 192, LINE)
    p.label("wave-reference", "기준", x + 11, 256, 54, MUTED)
    p.label("wave-input", "입력", x + 63, 256, 54, p.color)
    for values, color in ((job.spec.target, MUTED), (job.values, p.color)):
        amplitude, frequency, phase = values
        previous = None
        for step in range(81):
            t = step / 80
            px = x + t * span
            py = 192 + (amplitude + 1) * 8 * sin(tau * (t * (1 + 0.6 * frequency) + phase / 8))
            if previous is not None:
                p.line(*previous, px, py, color)
            previous = px, py
    for i, label in enumerate(("크기", "주파수", "위치")):
        px = x + i * span / 3
        color = p.color if job.selected == i else MUTED
        p.box(px, 105, span / 3 - 6, 30, color if job.selected == i else PANEL, fill=False)
        p.label(f"wave-{i}", f"{label}  {job.values[i]}", px + 10, 120, span / 3 - 20, color)


def _pressure(p: Panel, job: DeviceTask) -> None:
    centers = tuple(p.width * fraction for fraction in (0.20, 0.50, 0.80))
    for i, (x, end) in enumerate(zip(centers, centers[1:])):
        color = p.color if i == job.selected else LINE
        p.box(x + 35, 136, end - x - 70, 5, color)
        p.label(f"pipe-{i}", f"관 {i + 1}", (x + end) / 2 - 13, 118, 48, color)
    for i, (x, units) in enumerate(zip(centers, job.values)):
        p.box(x - 34, 127, 68, 118, PANEL)
        if units:
            p.box(x - 28, 130, 56, units * 11, (60, 153, 182))
        p.box(x - 34, 127, 68, 118, LINE, fill=False)
        p.line(x - 34, 163, x + 34, 163, p.color)
        p.label(f"chamber-{i}", f"{units} / 3", x - 16, 109, 56, TEXT)


INSTRUMENTS = {
    "scan": _scan, "interlock": _interlock, "rail": _rail, "balance": _balance,
    "pump": _pump, "wave": _wave, "pressure": _pressure,
}


def draw_device_task_panel(work: DeviceWork, width: int, height: int, text: Text) -> None:
    sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        pico2d.draw_rectangle(0, 0, width, height, 7, 12, 20, 184, filled=True)
    finally:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)
    job = work.job
    panel = Panel(width, height, job.spec.color, text)
    w = panel.width
    panel.box(-4, -5, w + 8, 430, DARK)
    panel.box(0, 0, w, 422, SURFACE)
    panel.box(0, 420, w, 3, panel.color)
    panel.box(24, 96, w - 48, 178, DARK)
    mode = "움직임 넣기" if work.connecting else "움직임 꺼내기"
    panel.label("device", f"{work.control.name}  ·  {mode}", 25, 395, w - 195, panel.color)
    stop_time = max(step.hold_ticks for step in work.pattern.steps) / LOGIC_FPS
    panel.label("motion", f"최대 정지 {stop_time:g}초", w - 150, 395, 125, MUTED)
    panel.label("title", job.spec.title, 25, 359, w - 50, TEXT, 1.55)
    tint = (251, 184, 137) if work.warning else panel.color
    panel.label("outcome", work.outcome, 25, 327, w - 50, tint)
    panel.label("objective", job.spec.objective, 25, 297, w - 50)
    INSTRUMENTS[job.spec.kind](panel, job)
    if job.feedback:
        panel.label("feedback", job.feedback, 25, 76, w - 50, panel.color)
    panel.line(25, 54, w - 25, 54, LINE)
    panel.label("keys", job.spec.keys, 25, 27, w - 145)
    panel.label("cancel", "Esc 취소", w - 104, 27, 80, MUTED)
