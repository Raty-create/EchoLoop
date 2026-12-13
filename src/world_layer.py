"""Depth-sort world sprites and raised geometry by their ground position."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from entities.player import Player
    from perspective import PerspectiveView
    from point_light import Occluder


class WorldLayer:
    def __init__(self) -> None:
        self._items: list[tuple[float, float, Callable[[], None]]] = []
        self.actors: list[Player] = []
        self.gate_occluders: list[Occluder] = []

    def add(self, ground_y: float, draw: Callable, *args: object, lateral_depth: float = 0) -> None:
        """Draw farther columns first when objects share a ground row."""
        self._items.append((ground_y, lateral_depth, partial(draw, *args)))

    def actor(self, actor: Player, camera: PerspectiveView) -> None:
        self.actors.append(actor)
        self.add(actor.y + actor.SPRITE_FOOT_OFFSET, actor.draw, camera)

    def draw(self) -> None:
        for _, _, draw in sorted(self._items, key=lambda item: (item[0], item[1]), reverse=True):
            draw()
