"""Fixed-frame input recording for echo playback."""

from __future__ import annotations

from dataclasses import dataclass

import pico2d


@dataclass(frozen=True)
class InputFrame:
    """Input state captured during one fixed game frame."""

    pressed_keys: frozenset[int]
    interacting: bool

    @property
    def is_moving(self) -> bool:
        movement_keys = {
            pico2d.SDLK_UP,
            pico2d.SDLK_DOWN,
            pico2d.SDLK_LEFT,
            pico2d.SDLK_RIGHT,
        }
        return bool(self.pressed_keys & movement_keys)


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
        """Return the number of frames containing movement input."""
        return sum(frame.is_moving for frame in self._frames)

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    def record_frame(
        self, pressed_keys: set[int] | frozenset[int], interacting: bool
    ) -> None:
        """Append one frame using a defensive copy of the pressed keys."""
        self._frames.append(InputFrame(frozenset(pressed_keys), interacting))

    def clear(self) -> None:
        """Discard the current recording."""
        self._frames.clear()
