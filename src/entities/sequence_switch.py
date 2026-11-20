"""Latch a circuit when its buttons receive fresh presses in order."""

from collections.abc import Sequence

from entities.player import Player
from systems.collision import AABB


class SequenceSwitch:
    def __init__(self, bounds: tuple[AABB, ...]) -> None:
        self.bounds = bounds
        self.reset()

    @property
    def is_complete(self) -> bool:
        return self.progress == len(self.bounds)

    def reset(self) -> None:
        self.progress = 0
        self._held_actors: set[Player] = set()

    def update(self, actors: Sequence[Player]) -> None:
        if self.is_complete:
            return
        held_actors = {actor for actor in actors if actor.is_interacting}
        fresh_actors = held_actors - self._held_actors
        self._held_actors = held_actors
        pressed = [
            index for index, bounds in enumerate(self.bounds)
            if any(actor.overlaps(bounds) for actor in fresh_actors)
        ]
        if pressed:
            self.progress = self.progress + 1 if pressed == [self.progress] else 0
