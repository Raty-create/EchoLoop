"""Collect a full attempt before checking the order of a player-only switch circuit."""

from entities.player import Player
from systems.collision import AABB


class SequenceSwitch:
    def __init__(self, bounds: tuple[AABB, ...]) -> None:
        self.bounds = bounds
        self._solution = tuple(range(len(bounds)))
        self.reset()

    @property
    def is_complete(self) -> bool:
        return self.entered == self._solution

    @property
    def entered(self) -> tuple[int, ...]:
        return tuple(self._entered)

    def reset(self) -> None:
        self._entered: list[int] = []
        self._was_held = False
        self.rejected = False

    def update(self, player: Player) -> None:
        if self.is_complete:
            return
        pressed = player.is_interacting and not self._was_held
        self._was_held = player.is_interacting
        if not pressed:
            return
        for index, bounds in enumerate(self.bounds):
            if player.overlaps(bounds):
                self.rejected = False
                self._entered.append(index)
                if len(self._entered) == len(self.bounds) and not self.is_complete:
                    self._entered.clear()
                    self.rejected = True
                break
