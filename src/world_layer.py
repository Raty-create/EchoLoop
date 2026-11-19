"""Depth-sort world sprites and raised geometry by their ground position."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from camera import Camera
    from entities.player import Player


class WorldLayer:
    def __init__(self) -> None:
        self._items: list[tuple[float, Callable[[], None]]] = []

    def add(self, ground_y: float, draw: Callable, *args: object) -> None:
        self._items.append((ground_y, partial(draw, *args)))

    def actor(self, actor: Player, camera: Camera | None) -> None:
        self.add(actor.y + actor.SPRITE_FOOT_OFFSET, actor.draw, camera)

    def draw(self) -> None:
        for _, draw in sorted(self._items, key=lambda item: item[0], reverse=True):
            draw()
