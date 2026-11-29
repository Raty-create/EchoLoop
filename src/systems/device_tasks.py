"""Calibration jobs performed before transferring a motion pattern."""

from dataclasses import dataclass
from typing import Literal

TaskInput = Literal["left", "right", "up", "down", "confirm"]


@dataclass(frozen=True)
class TaskSpec:
    kind: str
    title: str
    objective: str
    keys: str
    color: tuple[int, int, int]
    initial: tuple[int, ...] = ()
    target: tuple[int, ...] = ()


TASKS = {
    "inspection": TaskSpec(
        "scan", "정지점 센서 검사", "롤러의 표시된 센서를 1번부터 차례로 검사하세요.",
        "← → 스캐너 이동    Space 검사", (170, 216, 117), target=(2, 5, 7),
    ),
    "shutter": TaskSpec(
        "interlock", "방화 안전 회로", "상·하부 센서에 전원을 공급하고 시험 회로를 끄세요.",
        "← → 회로 선택    ↑ 켜기  ↓ 끄기    Space 검사", (246, 163, 101),
        (0, 1, 0), (1, 0, 1),
    ),
    "archive": TaskSpec(
        "rail", "기록함 운반 경로", "기록함을 검수대로 보내고 승강장으로 출고하세요.",
        "← → 분기 선택    ↑ ↓ 행선지 변경    Space 운반", (226, 186, 126), (0, 0), (1, 2),
    ),
    "lift": TaskSpec(
        "balance", "승강 하중 균형", "추를 옮겨 양쪽 추걸이의 하중을 같게 맞추세요.",
        "← → 추 옮기기    Space 균형 확인", (143, 199, 236), (2, 6), (4, 4),
    ),
    "cold_inspection": TaskSpec(
        "scan", "냉각 센서 역검사", "냉각 모듈의 센서를 우측 말단부터 번호순으로 검사하세요.",
        "← → 스캐너 이동    Space 검사", (117, 221, 214), (8,), (7, 4, 3, 1),
    ),
    "pump": TaskSpec(
        "pump", "피스톤 압력 동기화", "압력 바늘이 표시 구간을 지날 때 펄스를 세 번 기록하세요.",
        "Space 펄스 기록", (130, 219, 192),
    ),
    "socket": TaskSpec(
        "wave", "예비 신호 동기화", "크기·주파수·위치를 조절해 두 파형을 겹치세요.",
        "← → 항목 선택    ↑ ↓ 값 조절    Space 대조", (190, 169, 239), (1, 2, 0), (3, 1, 2),
    ),
    "valve": TaskSpec(
        "pressure", "배수 챔버 균압", "챔버 사이로 물을 옮겨 세 수위를 기준 눈금까지 맞추세요.",
        "← → 연결관 선택    ↑ 오른쪽  ↓ 왼쪽으로 이송    Space 검증", (113, 217, 230),
        (5, 0, 4), (3, 3, 3),
    ),
}


class DeviceTask:
    PUMP_CYCLE = 1.8
    PUMP_WINDOW = (0.58, 0.74)
    PUMP_PULSES = 3
    SCAN_LAST_SLOT = 8

    def __init__(self, task_id: str) -> None:
        self.spec = TASKS[task_id]
        self.values = list(self.spec.initial)
        self.selected = self.values[0] if self.spec.kind == "scan" and self.values else 0
        self.progress = 0
        self.elapsed = 0.0
        self.last_pulse = -1
        self.complete = False
        self.feedback = ""

    @property
    def pump_phase(self) -> float:
        return (self.elapsed / self.PUMP_CYCLE) % 1

    def update(self, delta_time: float) -> None:
        if self.spec.kind == "pump":
            self.elapsed += delta_time

    def press(self, action: TaskInput) -> None:
        if self.complete:
            return
        if action == "confirm":
            self._confirm()
            return

        kind = self.spec.kind
        if kind == "pump":
            return
        self.feedback = ""
        if kind == "scan":
            if action in ("left", "right"):
                step = 1 if action == "right" else -1
                self.selected = max(0, min(self.SCAN_LAST_SLOT, self.selected + step))
        elif kind == "balance":
            if action in ("left", "right"):
                self._move_unit(0, 1, toward_right=action == "right")
        elif action in ("left", "right"):
            count = len(self.values) - (kind == "pressure")
            step = 1 if action == "right" else -1
            self.selected = (self.selected + step) % count
        elif kind == "pressure":
            self._move_unit(self.selected, self.selected + 1, toward_right=action == "up")
        elif kind == "interlock":
            self.values[self.selected] = int(action == "up")
        else:
            maximum = 2 if kind == "rail" else 4
            step = 1 if action == "up" else -1
            value = self.values[self.selected]
            self.values[self.selected] = (value + step) % (maximum + 1)

    def _move_unit(self, left: int, right: int, *, toward_right: bool) -> None:
        source, destination = (left, right) if toward_right else (right, left)
        if self.values[source] > 0:
            self.values[source] -= 1
            self.values[destination] += 1

    def _confirm(self) -> None:
        if self.spec.kind == "scan":
            if self.selected != self.spec.target[self.progress]:
                self.feedback = "다음 번호가 표시된 센서 위에서 검사하세요."
                return
            self.progress += 1
            self.complete = self.progress == len(self.spec.target)
            self.feedback = "센서 신호 기록됨"
        elif self.spec.kind == "pump":
            cycle = int(self.elapsed / self.PUMP_CYCLE)
            if not self.PUMP_WINDOW[0] <= self.pump_phase <= self.PUMP_WINDOW[1]:
                self.feedback = "바늘이 표시 구간에 들어왔을 때 기록하세요."
                return
            if cycle == self.last_pulse:
                self.feedback = "다음 압력 주기를 기다리세요."
                return
            self.last_pulse = cycle
            self.progress += 1
            self.complete = self.progress == self.PUMP_PULSES
            self.feedback = "압력 펄스 기록됨"
        else:
            self.complete = tuple(self.values) == self.spec.target
            self.feedback = "" if self.complete else "아직 기준과 일치하지 않습니다. 설정을 다시 확인하세요."
