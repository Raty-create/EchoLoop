"""Record and replay a single echo without rewinding the facility."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from entities.clone import Clone
from entities.player import Player, PlayerDirection
from systems.collision import AABB
from systems.input_recorder import InputRecorder


@dataclass(frozen=True)
class RecordingStart:
    floor: int
    x: float
    y: float
    direction: PlayerDirection


class EchoSession:
    def __init__(self) -> None:
        self.recorder = InputRecorder()
        self.start: RecordingStart | None = None
        self.clone: Clone | None = None
        self.floor: int | None = None

    def toggle(self, player: Player, floor: int, size: tuple[int, int],
               intersects_solid: Callable[[AABB], bool]) -> bool:
        """Start recording, or place its echo and rewind the player when the origin is safe."""
        if self.start is None:
            self.start = RecordingStart(floor, player.x, player.y, player.direction)
            return True
        if not self.recorder.frame_count:
            return False
        origin = self.start
        if origin.floor != floor or intersects_solid(player._collision_bounds(origin.x, origin.y)):
            self.cancel_recording()
            return False
        self.clone = Clone(self.recorder.finish(), origin.x, origin.y, *size, intersects_solid)
        self.clone.direction = origin.direction
        self.floor = floor
        player.move_to(origin.x, origin.y)
        player.direction = origin.direction
        player.clear_input()
        self.start = None
        return True

    def record(self, player: Player, previous_position: tuple[float, float]) -> None:
        if self.start is not None:
            self.recorder.record_frame(player.pressed_keys, False, previous_position != (player.x, player.y))

    def cancel_recording(self) -> None:
        self.start = None
        self.recorder.clear()

    def clear(self) -> None:
        self.cancel_recording()
        self.clone = None
        self.floor = None
