"""Resolve switch-controlled door clearance and advance its visual travel."""

from __future__ import annotations

from collections.abc import Iterable

from entities.player import Player
from systems.collision import AABB


class DoorMotion:
    TRAVEL_SECONDS = 0.18

    def __init__(self, bounds: AABB) -> None:
        self._bounds = bounds
        self.open_fraction = 0.0

    def reset(self) -> None:
        self.open_fraction = 0.0

    def update(
        self, delta_time: float, requested_open: bool, was_open: bool, actors: Iterable[Player],
    ) -> bool:
        occupied = any(actor.overlaps(self._bounds) for actor in actors)
        opened = requested_open or (was_open and occupied)
        step = delta_time / self.TRAVEL_SECONDS
        if opened and occupied:
            self.open_fraction = 1.0
        elif opened:
            self.open_fraction = min(1.0, self.open_fraction + step)
        else:
            self.open_fraction = max(0.0, self.open_fraction - step)
        return opened
