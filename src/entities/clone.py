"""Echo clone that replays a recorded input sequence."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

from camera import Camera
from entities.player import Player
from systems.input_recorder import Recording


class CloneState(Enum):
    """Gameplay states an echo clone can enter."""

    REPLAY = auto()
    WARNING = auto()
    CHASE = auto()
    REMOVED = auto()


class Clone(Player):
    """A player copy driven by a fixed-frame recording."""

    SPRITE_SHEET_PATH = Path(__file__).parents[2] / "assets" / "clone_blue_sheet.png"

    def __init__(
        self,
        recording: Recording,
        x: float,
        y: float,
        canvas_width: int,
        canvas_height: int,
        is_solid_at: Callable[[float, float], bool] | None = None,
    ) -> None:
        super().__init__(x, y, canvas_width, canvas_height, is_solid_at)
        self.recording = recording
        self.clone_state = CloneState.REPLAY
        self._replay_frame = 0
        self._final_interaction = bool(
            recording.frames and recording.frames[-1].interacting
        )

    @property
    def replay_frame(self) -> int:
        """Return the number of recorded frames already consumed."""
        return self._replay_frame

    @property
    def replay_finished(self) -> bool:
        return self._replay_frame >= len(self.recording.frames)

    def update(self, delta_time: float) -> None:
        """Replay the next recorded input frame, then stand still."""
        if self.clone_state is CloneState.REMOVED:
            return

        if not self.replay_finished:
            frame = self.recording.frames[self._replay_frame]
            self._replay_frame += 1
            self.apply_input(frame.pressed_keys, frame.interacting, delta_time)
            return

        # Once playback ends the echo stops moving but keeps holding an
        # interaction that was active on the final frame. This lets a clone
        # keep a switch pressed while the player passes through the door.
        self.apply_input(frozenset(), self._final_interaction, delta_time)

    def remove(self) -> None:
        """Remove the echo from play, returning its slot to the stage."""
        self.clone_state = CloneState.REMOVED

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the replay sprite unless the echo has been removed."""
        if self.clone_state is CloneState.REMOVED:
            return
        super().draw(camera)
