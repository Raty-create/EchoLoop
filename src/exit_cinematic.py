"""Camera beat that shows the stage exit opening once every condition is met.

While the beat runs the main loop holds the player, echoes and recorder still,
like a hit-stop, so recordings and replays stay frame-aligned. Only the exit's
own opening clock keeps moving, and it would reach the same open state anyway.
"""

from __future__ import annotations

from enum import Enum, auto

from effects import Effects
from stages.tile_map import TileMap

Point = tuple[float, float]


class ExitPhase(Enum):
    STALL = auto()
    PAN = auto()
    OPEN = auto()
    HOLD = auto()
    RETURN = auto()


class ExitCinematic:
    """Pan to the exit, open it under a rumble, linger, then pan back.

    When the player has never seen the whole exit, the camera stays put and
    the game only stalls for a moment under the same rumble.
    """

    PAN_SECONDS = 0.5
    # The leaves open at this fraction of their normal speed while the camera watches.
    LEAF_RATE = 0.45
    SHAKE_STRENGTH = 0.45
    HOLD_SECONDS = 2.0
    RETURN_SECONDS = 0.5
    STALL_SECONDS = 1.0

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget the exit state, e.g. after a load, restart or new round."""
        self._was_unlocked = False
        self.phase: ExitPhase | None = None
        self._target: Point = (0.0, 0.0)
        self._phase_elapsed = 0.0

    @property
    def active(self) -> bool:
        return self.phase is not None

    def observe(self, unlocked: bool, target: Point, exit_seen: bool = True, effects: Effects | None = None) -> None:
        """Start the beat on the tick the exit becomes unlocked."""
        if unlocked and not self._was_unlocked and not self.active:
            self.phase = ExitPhase.PAN if exit_seen else ExitPhase.STALL
            self._target = target
            self._phase_elapsed = 0.0
            if not exit_seen and effects is not None:
                effects.shake(self.SHAKE_STRENGTH, self.STALL_SECONDS)
        self._was_unlocked = unlocked

    def update(self, delta_time: float, tile_map: TileMap, player: Point, effects: Effects) -> Point:
        """Advance one tick and return the point the camera should follow."""
        self._phase_elapsed += delta_time
        phase = self.phase
        if phase is ExitPhase.STALL:
            if self._phase_elapsed >= self.STALL_SECONDS - 1e-9:
                self.phase = None
            return player
        if phase is ExitPhase.PAN:
            if self._phase_elapsed >= self.PAN_SECONDS - 1e-9:
                self._enter(ExitPhase.OPEN)
                effects.shake(self.SHAKE_STRENGTH, TileMap.EXIT_OPEN_SECONDS / self.LEAF_RATE + 0.15)
        elif phase is ExitPhase.OPEN:
            tile_map.update_exit(True, delta_time * self.LEAF_RATE)
            if tile_map.exit_animation_finished:
                self._enter(ExitPhase.HOLD)
        elif phase is ExitPhase.HOLD:
            tile_map.update_exit(True, delta_time)
            if self._phase_elapsed >= self.HOLD_SECONDS - 1e-9:
                self._enter(ExitPhase.RETURN)
        else:
            tile_map.update_exit(True, delta_time)
            if self._phase_elapsed >= self.RETURN_SECONDS - 1e-9:
                self.phase = None
            return player
        return self._target

    def _enter(self, phase: ExitPhase) -> None:
        self.phase = phase
        self._phase_elapsed = 0.0
