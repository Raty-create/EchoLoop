"""Capture each round from its first movement and retain the previous round's echo."""

from __future__ import annotations

from collections.abc import Callable

from entities.clone import Clone
from entities.player import Player, PlayerDirection
from systems.collision import AABB
from systems.input_recorder import InputRecorder, RecordedPose


class EchoSession:
    def __init__(self) -> None:
        self.recorder = InputRecorder()
        self.clone: Clone | None = None
        self.round_number = 1
        self._spawn_floor: int | None = None

    @property
    def floor(self) -> int | None:
        if self.clone is None:
            return None
        pose = self.clone.replay_pose
        return pose.floor if pose is not None else self._spawn_floor

    def record(self, player: Player, pose: RecordedPose, *, moved: bool) -> None:
        if moved or self.recorder.frame_count:
            self.recorder.record_frame(player.pressed_keys, player.is_interacting, moved, pose)

    def replay_round(self, player: Player, spawn: RecordedPose, size: tuple[int, int],
                     intersects_solid: Callable[[AABB], bool]) -> bool:
        if not self.recorder.frame_count:
            return False
        self.clone = Clone(self.recorder.finish(), spawn.x, spawn.y, *size, intersects_solid)
        self._spawn_floor = spawn.floor
        self.round_number += 1
        player.enter_map(spawn.x, spawn.y, *size)
        player.direction = PlayerDirection.DOWN
        return True

    def dismiss(self) -> None:
        self.clone = None
        self._spawn_floor = None
