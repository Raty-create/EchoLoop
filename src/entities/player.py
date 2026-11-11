"""Player entity and keyboard movement."""

from __future__ import annotations

import math
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

import pico2d


class PlayerState(Enum):
    """Animation states represented by the player sprite sheet."""

    IDLE = auto()
    MOVE = auto()
    INTERACT = auto()
    DEAD = auto()


class PlayerDirection(Enum):
    """Directions represented by the player sprite sheet."""

    DOWN = 0
    LEFT = 1
    RIGHT = 2
    UP = 3


class Player:
    """Player controlled by the arrow keys."""

    SIZE = 24
    SPRITE_SIZE = 32
    SPEED = 240.0
    ANIMATION_FPS = 8.0
    SPRITE_COLUMNS_PER_DIRECTION = 8
    SPRITE_SHEET_PATH = (
        Path(__file__).parents[2] / "assets" / "player_spritesheet.png"
    )

    def __init__(
        self,
        x: float,
        y: float,
        canvas_width: int,
        canvas_height: int,
        is_solid_at: Callable[[float, float], bool] | None = None,
    ) -> None:
        self.x = x
        self.y = y
        self._canvas_width = canvas_width
        self._canvas_height = canvas_height
        self._is_solid_at = is_solid_at
        self._pressed_keys: set[int] = set()
        self.is_interacting = False
        self.state = PlayerState.IDLE
        self.direction = PlayerDirection.DOWN
        self._animation_frame = 0
        self._animation_time = 0.0
        self._sprite_sheet: pico2d.Image | None = None

    def handle_key_event(self, event_type: int, key: int) -> None:
        """Update the set of currently pressed movement keys."""
        movement_keys = {
            pico2d.SDLK_UP,
            pico2d.SDLK_DOWN,
            pico2d.SDLK_LEFT,
            pico2d.SDLK_RIGHT,
        }
        if key == pico2d.SDLK_SPACE:
            if event_type == pico2d.SDL_KEYDOWN:
                self.is_interacting = True
            elif event_type == pico2d.SDL_KEYUP:
                self.is_interacting = False
            return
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

        is_moving = horizontal != 0 or vertical != 0
        if is_moving:
            self._update_direction(horizontal, vertical)

            direction_length = math.hypot(horizontal, vertical)
            movement_x = horizontal / direction_length * self.SPEED * delta_time
            movement_y = vertical / direction_length * self.SPEED * delta_time

            if self._can_move_to(self.x + movement_x, self.y):
                self.x += movement_x
            if self._can_move_to(self.x, self.y + movement_y):
                self.y += movement_y

            half_size = self.SIZE / 2
            self.x = max(half_size, min(self.x, self._canvas_width - half_size))
            self.y = max(half_size, min(self.y, self._canvas_height - half_size))

        self._update_animation_state(is_moving, delta_time)

    def set_dead(self) -> None:
        """Switch to the non-looping death animation."""
        self.state = PlayerState.DEAD
        self._animation_frame = 0
        self._animation_time = 0.0

    def _update_direction(self, horizontal: int, vertical: int) -> None:
        if horizontal < 0:
            self.direction = PlayerDirection.LEFT
        elif horizontal > 0:
            self.direction = PlayerDirection.RIGHT
        elif vertical < 0:
            self.direction = PlayerDirection.DOWN
        else:
            self.direction = PlayerDirection.UP

    def _update_animation_state(self, is_moving: bool, delta_time: float) -> None:
        if self.state is PlayerState.DEAD:
            max_frame = self.SPRITE_COLUMNS_PER_DIRECTION - 1
        elif self.is_interacting:
            self.state = PlayerState.INTERACT
            max_frame = self.SPRITE_COLUMNS_PER_DIRECTION - 1
        elif is_moving:
            self.state = PlayerState.MOVE
            max_frame = self.SPRITE_COLUMNS_PER_DIRECTION - 1
        else:
            self.state = PlayerState.IDLE
            max_frame = 1

        self._animation_time += delta_time
        while self._animation_time >= 1.0 / self.ANIMATION_FPS:
            self._animation_time -= 1.0 / self.ANIMATION_FPS
            self._animation_frame = min(self._animation_frame + 1, max_frame)
            if self.state is not PlayerState.DEAD and self._animation_frame == max_frame:
                self._animation_frame = 0

    def _can_move_to(self, x: float, y: float) -> bool:
        """Return whether the player's four corners avoid solid tiles."""
        if self._is_solid_at is None:
            return True

        half_size = self.SIZE / 2
        return not any(
            self._is_solid_at(corner_x, corner_y)
            for corner_x in (x - half_size, x + half_size)
            for corner_y in (y - half_size, y + half_size)
        )

    def draw(self) -> None:
        """Draw the current state, direction, and animation frame."""
        if self._sprite_sheet is None:
            self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))

        direction_offset = (
            self.direction.value * self.SPRITE_COLUMNS_PER_DIRECTION
        )
        frame_column = direction_offset + self._animation_frame
        state_row = list(PlayerState).index(self.state)
        sheet_height = self.SPRITE_SIZE * len(PlayerState)
        source_bottom = sheet_height - (state_row + 1) * self.SPRITE_SIZE
        self._sprite_sheet.clip_draw(
            frame_column * self.SPRITE_SIZE,
            source_bottom,
            self.SPRITE_SIZE,
            self.SPRITE_SIZE,
            self.x,
            self.y,
            self.SPRITE_SIZE,
            self.SPRITE_SIZE,
        )
