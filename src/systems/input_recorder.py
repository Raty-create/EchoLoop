"""Fixed-frame input recording for echo playback."""

from __future__ import annotations

from dataclasses import dataclass

import pico2d

LOGIC_FPS = 60.0
BASE_AWAKENING_SECONDS = 15.0
MIN_AWAKENING_SECONDS = 4.0


@dataclass(frozen=True)
class InputFrame:
    """Input state captured during one fixed game frame."""

    pressed_keys: frozenset[int]
    interacting: bool
    moved: bool = False


@dataclass(frozen=True)
class Recording:
    """A completed fixed-frame recording and its awakening cost."""

    frames: tuple[InputFrame, ...]

    @property
    def movement_frame_count(self) -> int:
        """Return how many frames actually changed the actor's position."""
        return sum(frame.moved for frame in self.frames)

    @property
    def movement_seconds(self) -> float:
        """Return recorded movement time in seconds."""
        return self.movement_frame_count / LOGIC_FPS

    @property
    def awakening_seconds(self) -> float:
        """Return the echo's awakening delay: 15s minus movement time, min 4s."""
        return max(
            MIN_AWAKENING_SECONDS,
            BASE_AWAKENING_SECONDS - self.movement_seconds,
        )


class InputRecorder:
    """Store player input as immutable fixed-frame snapshots."""

    def __init__(self) -> None:
        self._frames: list[InputFrame] = []

    @property
    def frames(self) -> tuple[InputFrame, ...]:
        """Return the captured frames without exposing mutable storage."""
        return tuple(self._frames)

    @property
    def movement_frame_count(self) -> int:
        """Return the number of frames that moved the actor."""
        return sum(frame.moved for frame in self._frames)

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    def record_frame(
        self,
        pressed_keys: set[int] | frozenset[int],
        interacting: bool,
        moved: bool = False,
    ) -> None:
        """Append one frame using a defensive copy of the pressed keys."""
        self._frames.append(InputFrame(frozenset(pressed_keys), interacting, moved))

    def finish(self) -> Recording:
        """Return an immutable recording and clear the recorder for the next round."""
        recording = Recording(tuple(self._frames))
        self.clear()
        return recording

    def clear(self) -> None:
        """Discard the current recording."""
        self._frames.clear()
