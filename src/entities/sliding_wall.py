"""A wall panel which retracts north while its switch is held."""

from __future__ import annotations

from collections.abc import Iterable

from entities.player import Player
from systems.collision import AABB, centered_bounds


class SlidingWall:
    SPEED = 160.0

    def __init__(self, x: float, y: float, size: int) -> None:
        self.x = x
        self.y = y
        self._closed_y = y
        self._open_y = y + size
        self._half_size = size / 2

    @property
    def bounds(self) -> AABB:
        return centered_bounds(self.x, self.y, self._half_size, self._half_size)

    @property
    def is_open(self) -> bool:
        return self.y == self._open_y

    @property
    def open_fraction(self) -> float:
        return (self.y - self._closed_y) / (self._open_y - self._closed_y)

    def update(self, delta_time: float, active: bool, actors: Iterable[Player]) -> None:
        if active:
            self.y = min(self._open_y, self.y + self.SPEED * delta_time)
            return
        next_y = max(self._closed_y, self.y - self.SPEED * delta_time)
        swept = (self.x - self._half_size, self.x + self._half_size,
                 next_y - self._half_size, self.y + self._half_size)
        if not any(actor.overlaps(swept) for actor in actors):
            self.y = next_y

    def blocks(self, bounds: AABB) -> bool:
        left, right, bottom, top = bounds
        wall_left, wall_right, wall_bottom, wall_top = self.bounds
        return left < wall_right and right > wall_left and bottom < wall_top and top > wall_bottom
