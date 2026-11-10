"""Player entity and keyboard movement."""

from __future__ import annotations

import math
from collections.abc import Set

import pico2d


class Player:
    """Player controlled by the arrow keys."""

    SIZE = 24
    SPEED = 240.0

    def __init__(self, x: float, y: float, canvas_width: int, canvas_height: int) -> None:
        self.x = x
        self.y = y
        self._canvas_width = canvas_width
        self._canvas_height = canvas_height
        self._pressed_keys: set[int] = set()

    def handle_key_event(self, event_type: int, key: int) -> None:
        """Update the set of currently pressed movement keys."""
        movement_keys = {
            pico2d.SDLK_UP,
            pico2d.SDLK_DOWN,
            pico2d.SDLK_LEFT,
            pico2d.SDLK_RIGHT,
        }
        if key not in movement_keys:
            return

        if event_type == pico2d.SDL_KEYDOWN:
            self._pressed_keys.add(key)
        elif event_type == pico2d.SDL_KEYUP:
            self._pressed_keys.discard(key)

    def update(self, delta_time: float) -> None:
        """Move in the pressed directions and stay inside the canvas."""
        horizontal = int(pico2d.SDLK_RIGHT in self._pressed_keys) - int(
            pico2d.SDLK_LEFT in self._pressed_keys
        )
        vertical = int(pico2d.SDLK_UP in self._pressed_keys) - int(
            pico2d.SDLK_DOWN in self._pressed_keys
        )

        if horizontal == 0 and vertical == 0:
            return

        direction_length = math.hypot(horizontal, vertical)
        self.x += horizontal / direction_length * self.SPEED * delta_time
        self.y += vertical / direction_length * self.SPEED * delta_time

        half_size = self.SIZE / 2
        self.x = max(half_size, min(self.x, self._canvas_width - half_size))
        self.y = max(half_size, min(self.y, self._canvas_height - half_size))

    def draw(self) -> None:
        """Draw the player as a temporary visible placeholder."""
        half_size = self.SIZE / 2
        pico2d.draw_rectangle(
            self.x - half_size,
            self.y - half_size,
            self.x + half_size,
            self.y + half_size,
            r=70,
            g=150,
            b=255,
            filled=True,
        )
