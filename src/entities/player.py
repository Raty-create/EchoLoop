"""Player entity and keyboard movement."""

from __future__ import annotations

import math
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

import pico2d

from camera import Camera


class PlayerState(Enum):
    """Animation states represented by the player sprite sheet."""

    IDLE = auto()
    MOVE = auto()
    INTERACT = auto()
    DEAD = auto()


class PlayerDirection(Enum):
    """Directions represented by the player sprite sheet."""

    DOWN = 0
    DOWN_LEFT = 1
    LEFT = 2
    UP_LEFT = 3
    UP = 4
    UP_RIGHT = 5
    RIGHT = 6
    DOWN_RIGHT = 7


class Player:
    """Player controlled by the arrow keys."""

    SIZE = 24
    SPRITE_WIDTH = 256
    SPRITE_HEIGHT = 252
    RENDER_SIZE = 32
    SPEED = 240.0
    ANIMATION_FPS = 8.0
    DIRECTION_ROWS = {
        PlayerDirection.UP: 0,
        PlayerDirection.UP_RIGHT: 1,
        PlayerDirection.RIGHT: 2,
        PlayerDirection.DOWN_RIGHT: 3,
        PlayerDirection.DOWN: 4,
        PlayerDirection.DOWN_LEFT: 5,
        PlayerDirection.LEFT: 6,
        PlayerDirection.UP_LEFT: 7,
    }
    STATE_ROW_RANGES = {
        PlayerState.IDLE: (0, 7),
        PlayerState.MOVE: (7, 8),
        PlayerState.INTERACT: (15, 8),
        PlayerState.DEAD: (23, 8),
    }
    STATE_FRAME_COUNTS = {
        PlayerState.IDLE: 1,
        PlayerState.MOVE: 8,
        PlayerState.INTERACT: 8,
        PlayerState.DEAD: 8,
    }
    SPRITE_SHEET_WIDTH = 2048
    SPRITE_SHEET_HEIGHT = 7820
    SPRITE_SHEET_PATH = (
        Path(__file__).parents[2] / "assets" / "EchoLoop_character_sheet.png"
    )

    # Vertical offset (in source pixels) applied to each animation frame so the
    # character's visual center stays aligned with the entity center. The sheet
    # places each frame on its own 252px row, but the first IDLE frame and the
    # DEAD/INTERACT frames are drawn with the body shifted down inside the cell,
    # so we lift those frames by this many pixels when clipping.
    VERTICAL_OFFSETS: dict[int, int] = {

        PlayerState.IDLE: 6,

        PlayerState.MOVE: 0,

        PlayerState.INTERACT: 2,

        PlayerState.DEAD: 3,

    }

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
        self._animation_state = PlayerState.IDLE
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

    @property
    def pressed_keys(self) -> frozenset[int]:
        """Return the current movement keys as an immutable snapshot."""
        return frozenset(self._pressed_keys)

    def move_to(self, x: float, y: float) -> None:
        """Teleport the player, used when a new stage round starts."""
        self.x = x
        self.y = y

    def update(self, delta_time: float) -> None:
        """Move using the currently pressed keys."""
        self.apply_input(self._pressed_keys, self.is_interacting, delta_time)

    def apply_input(
        self,
        pressed_keys: set[int] | frozenset[int],
        interacting: bool,
        delta_time: float,
    ) -> None:
        """Apply one frame of input using the shared player movement rules."""
        self.is_interacting = interacting
        horizontal = int(pico2d.SDLK_RIGHT in pressed_keys) - int(
            pico2d.SDLK_LEFT in pressed_keys
        )
        vertical = int(pico2d.SDLK_UP in pressed_keys) - int(
            pico2d.SDLK_DOWN in pressed_keys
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
        self._animation_state = PlayerState.DEAD

    def _update_direction(self, horizontal: int, vertical: int) -> None:
        directions = {
            (-1, -1): PlayerDirection.DOWN_LEFT,
            (0, -1): PlayerDirection.DOWN,
            (1, -1): PlayerDirection.DOWN_RIGHT,
            (-1, 0): PlayerDirection.LEFT,
            (1, 0): PlayerDirection.RIGHT,
            (-1, 1): PlayerDirection.UP_LEFT,
            (0, 1): PlayerDirection.UP,
            (1, 1): PlayerDirection.UP_RIGHT,
        }
        self.direction = directions[(horizontal, vertical)]

    def _update_animation_state(self, is_moving: bool, delta_time: float) -> None:
        if self.state is PlayerState.DEAD:
            animation_state = PlayerState.DEAD
        elif self.is_interacting:
            self.state = PlayerState.INTERACT
            animation_state = PlayerState.INTERACT
        elif is_moving:
            self.state = PlayerState.MOVE
            animation_state = PlayerState.MOVE
        else:
            self.state = PlayerState.IDLE
            animation_state = PlayerState.IDLE

        frame_count = self.STATE_FRAME_COUNTS[animation_state]
        max_frame = frame_count - 1
        if self._animation_state is not animation_state:
            self._animation_frame = 0
            self._animation_time = 0.0
            self._animation_state = animation_state

        self._animation_time += delta_time
        while self._animation_time >= 1.0 / self.ANIMATION_FPS:
            self._animation_time -= 1.0 / self.ANIMATION_FPS
            self._animation_frame = min(self._animation_frame + 1, max_frame)
            if animation_state is not PlayerState.DEAD and self._animation_frame == max_frame:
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

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the current state, direction, and animation frame."""
        if self._sprite_sheet is None:
            self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))

        state_start, direction_count = self.STATE_ROW_RANGES[self.state]
        direction_row = min(self.DIRECTION_ROWS[self.direction], direction_count - 1)
        frame_row = state_start + direction_row
        frame_column = min(
            self._animation_frame,
            self.STATE_FRAME_COUNTS[self.state] - 1,
        )
        source_bottom = (
            self.SPRITE_SHEET_HEIGHT
            - (frame_row + 1) * self.SPRITE_HEIGHT
            + self.VERTICAL_OFFSETS[self.state]
        )
        screen_x, screen_y = (
            camera.world_to_screen(self.x, self.y)
            if camera is not None
            else (self.x, self.y)
        )
        self._sprite_sheet.clip_composite_draw(
            frame_column * self.SPRITE_WIDTH,
            source_bottom,
            self.SPRITE_WIDTH,
            self.SPRITE_HEIGHT,
            0,
            "none",
            screen_x,
            screen_y,
            self.RENDER_SIZE,
            self.RENDER_SIZE,
        )
