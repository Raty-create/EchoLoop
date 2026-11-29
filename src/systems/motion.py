"""Fixed-tick motion patterns with one shared inventory slot."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

LOGIC_FPS = 60


@dataclass(frozen=True)
class MotionStep:
    target: float
    travel_ticks: int
    hold_ticks: int

    def __post_init__(self) -> None:
        if not 0 <= self.target <= 1 or self.travel_ticks < 1 or self.hold_ticks < 0:
            raise ValueError("Invalid motion step.")


@dataclass(frozen=True)
class MotionPattern:
    name: str
    steps: tuple[MotionStep, ...]

    def __post_init__(self) -> None:
        if not self.steps:
            raise ValueError("A motion pattern needs at least one step.")


class MotionDevice:
    """An actuator keeps its exact pose when its pattern is extracted."""

    def __init__(self, pose: float = 0.0, pattern: MotionPattern | None = None) -> None:
        self.pose = pose
        self.pattern = None
        self.phase = self.elapsed = 0
        self._origin = pose
        if pattern is not None:
            self.connect(pattern)

    def connect(self, pattern: MotionPattern, *, depart: bool = False) -> None:
        self.pattern = pattern
        self.phase = self.elapsed = 0
        if depart:
            self.phase = next((index for index, step in enumerate(pattern.steps)
                               if step.target != self.pose), 0)
        self._origin = self.pose

    def tick(self, obstructed: Callable[[float], bool]) -> None:
        if self.pattern is None:
            return
        step = self.pattern.steps[self.phase]
        elapsed = self.elapsed + 1
        travel = min(1.0, elapsed / step.travel_ticks)
        pose = self._origin + (step.target - self._origin) * travel
        if travel == 1.0:
            pose = step.target
        if obstructed(pose):
            return
        self.pose, self.elapsed = pose, elapsed
        if elapsed >= step.travel_ticks + step.hold_ticks:
            self.phase = (self.phase + 1) % len(self.pattern.steps)
            self.elapsed = 0
            self._origin = self.pose


class MotionNetwork:
    def __init__(self, devices: dict[str, MotionDevice]) -> None:
        self.devices = devices
        self.carried: MotionPattern | None = None

    def transfer(self, device_id: str, *, depart: bool = False) -> bool:
        device = self.devices[device_id]
        if self.carried is None and device.pattern is not None:
            self.carried, device.pattern = device.pattern, None
            return True
        if self.carried is not None and device.pattern is None:
            device.connect(self.carried, depart=depart)
            self.carried = None
            return True
        return False
