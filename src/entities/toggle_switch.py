"""A latching switch driven by fresh interaction inputs from actors."""

from collections.abc import Sequence

from entities.player import Player
from systems.collision import AABB


class ToggleSwitch:
    def __init__(self, bounds: AABB) -> None:
        self.bounds = bounds
        self.reset()

    def reset(self) -> None:
        self.is_on = False
        self._held_actors: set[Player] = set()

    def update(self, actors: Sequence[Player]) -> bool:
        held_actors = {actor for actor in actors if actor.is_interacting}
        if any(actor.overlaps(self.bounds) for actor in held_actors - self._held_actors):
            self.is_on = not self.is_on
        self._held_actors = held_actors
        return self.is_on
