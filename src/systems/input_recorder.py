"""Fixed-frame input recording for echo playback."""

from __future__ import annotations

from dataclasses import dataclass

from systems.motion import LOGIC_FPS

BASE_AWAKENING_SECONDS = 15.0
MIN_AWAKENING_SECONDS = 4.0


def _awakening_seconds(movement_frames: int) -> float:
    return max(MIN_AWAKENING_SECONDS, BASE_AWAKENING_SECONDS - movement_frames / LOGIC_FPS)


@dataclass(frozen=True)
class RecordedPose:
    """Local pose for a frame, including scripted floor travel."""

    floor: int
    x: float
    y: float
    height: float = 0.0


@dataclass(frozen=True)
class InputFrame:
    """Input state captured during one fixed game frame."""

    pressed_keys: frozenset[int]
    interacting: bool
    moved: bool = False
    pose: RecordedPose | None = None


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
        return _awakening_seconds(self.movement_frame_count)


class InputRecorder:
    """Store player input as immutable fixed-frame snapshots."""

    def __init__(self) -> None:
        self._frames: list[InputFrame] = []
        self._movement_frame_count = 0

    @property
    def frames(self) -> tuple[InputFrame, ...]:
        """Return the captured frames without exposing mutable storage."""
        return tuple(self._frames)

    @property
    def movement_frame_count(self) -> int:
        """Return the number of frames that moved the actor."""
        return self._movement_frame_count

    @property
    def awakening_seconds(self) -> float:
        """Return the predicted awakening delay for the current recording."""
        return _awakening_seconds(self.movement_frame_count)

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    def record_frame(
        self,
        pressed_keys: set[int] | frozenset[int],
        interacting: bool,
        moved: bool = False,
        pose: RecordedPose | None = None,
    ) -> None:
        """Append one frame using a defensive copy of the pressed keys."""
        self._frames.append(InputFrame(frozenset(pressed_keys), interacting, moved, pose))
        self._movement_frame_count += moved

    def finish(self, *, end_interacting: bool | None = None) -> Recording:
        """Freeze the recording, including a late change to the interaction key."""
        if (
            self._frames
            and end_interacting is not None
            and self._frames[-1].interacting != end_interacting
        ):
            self.record_frame(frozenset(), end_interacting)
        recording = Recording(tuple(self._frames))
        self.clear()
        return recording

    def clear(self) -> None:
        """Discard the current recording."""
        self._frames.clear()
        self._movement_frame_count = 0
