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

    COLLISION_WIDTH = 32
    COLLISION_HEIGHT = 24
    SPRITE_WIDTH = 256
    SPRITE_HEIGHT = 256
    RENDER_SIZE = 48
    COLLISION_VERTICAL_OFFSET = -8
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
    IDLE_DIRECTION_ROWS = {
        PlayerDirection.DOWN_LEFT: 5,
        PlayerDirection.LEFT: 5,
        PlayerDirection.UP_LEFT: 6,
    }
    STATE_ROW_RANGES = {
        PlayerState.IDLE: (0, 7),
        PlayerState.MOVE: (7, 8),
        PlayerState.INTERACT: (15, 8),
        PlayerState.DEAD: (23, 8),
    }
    # The sheet has transparent separators between state groups, so logical
    # row numbers cannot be converted to pixel positions by simple addition.
    STATE_TOP_OFFSETS = {
        PlayerState.IDLE: 0,
        PlayerState.MOVE: 1824,
        PlayerState.INTERACT: 3968,
        PlayerState.DEAD: 6032,
    }
    IDLE_FRAME_BOUNDS = {
        0: (107, 13, 228, 254),
        1: (105, 10, 227, 255),
        2: (113, 6, 218, 256),
        3: (101, 11, 235, 254),
        4: (101, 7, 234, 255),
        5: (107, 7, 219, 255),
        6: (110, 4, 221, 254),
    }
    # Alpha bounds measured from the MOVE rows whose artwork touches a cell
    # edge. Cropping these bounds prevents adjacent row pixels from being
    # rendered while preserving the original cell's foot anchor.
    MOVE_FRAME_BOUNDS = {
        0: (
            (92, 1, 238, 264),
            (85, 0, 225, 264),
            (85, 0, 223, 264),
            (81, 0, 222, 264),
            (78, 0, 214, 264),
            (74, 1, 220, 264),
            (70, 1, 209, 264),
            (69, 0, 207, 264),
        ),
        1: (
            (86, 8, 240, 263),
            (84, 8, 233, 263),
            (83, 8, 234, 263),
            (82, 8, 223, 263),
            (73, 8, 228, 263),
            (71, 8, 209, 263),
            (57, 8, 214, 263),
            (51, 8, 203, 263),
        ),
        2: (
            (96, 0, 221, 256),
            (94, 0, 220, 256),
            (93, 0, 220, 256),
            (91, 0, 215, 256),
            (87, 0, 214, 256),
            (83, 0, 209, 256),
            (80, 0, 205, 256),
            (73, 0, 197, 256),
        ),
        3: (
            (78, 14, 226, 274),
            (81, 14, 236, 275),
            (68, 14, 223, 276),
            (62, 14, 210, 273),
            (62, 18, 209, 276),
            (56, 14, 212, 276),
            (48, 14, 203, 275),
            (46, 13, 196, 267),
        ),
        4: (
            (85, 24, 234, 290),
            (70, 26, 220, 288),
            (64, 26, 220, 290),
            (67, 26, 217, 290),
            (63, 26, 223, 290),
            (58, 26, 214, 290),
            (57, 26, 210, 290),
            (51, 26, 209, 290),
        ),
        5: (
            (60, 39, 211, 293),
            (54, 39, 209, 301),
            (44, 39, 201, 302),
            (48, 44, 196, 302),
            (46, 39, 196, 299),
            (33, 40, 189, 302),
            (20, 39, 176, 301),
            (31, 39, 180, 300),
        ),
        6: (
            (84, 60, 215, 330),
            (75, 60, 208, 330),
            (79, 60, 212, 328),
            (71, 60, 207, 330),
            (69, 60, 205, 330),
            (66, 60, 200, 328),
            (65, 60, 198, 330),
            (60, 60, 194, 330),
        ),
        7: (
            (84, 74, 228, 328),
            (78, 74, 220, 328),
            (78, 74, 214, 328),
            (70, 74, 214, 327),
            (73, 74, 211, 328),
            (61, 75, 209, 328),
            (58, 74, 205, 328),
            (53, 74, 196, 328),
        ),
    }
    INTERACT_FRAME_BOUNDS = {
        0: (
            (86, 8, 206, 249),
            (62, 8, 212, 249),
            (61, 8, 212, 249),
            (62, 8, 215, 249),
            (60, 8, 208, 249),
            (54, 8, 196, 249),
            (51, 8, 178, 249),
            (51, 8, 174, 249),
        ),
        1: (
            (89, 10, 204, 249),
            (67, 10, 219, 249),
            (68, 10, 223, 249),
            (68, 10, 219, 249),
            (65, 10, 219, 249),
            (61, 10, 200, 249),
            (57, 10, 179, 249),
            (58, 10, 173, 249),
        ),
        2: (
            (83, 1, 193, 247),
            (63, 1, 212, 247),
            (61, 0, 223, 247),
            (62, 1, 224, 247),
            (58, 0, 219, 247),
            (57, 0, 199, 247),
            (52, 0, 167, 247),
            (57, 0, 167, 247),
        ),
        3: (
            (78, 4, 207, 244),
            (58, 5, 217, 256),
            (59, 5, 209, 256),
            (60, 5, 210, 244),
            (55, 5, 217, 244),
            (58, 5, 208, 256),
            (52, 4, 182, 256),
            (51, 4, 181, 256),
        ),
        4: (
            (78, 0, 207, 247),
            (58, 0, 185, 247),
            (58, 0, 186, 247),
            (58, 0, 181, 247),
            (55, 0, 180, 247),
            (53, 0, 194, 247),
            (52, 0, 183, 247),
            (51, 0, 181, 247),
        ),
        5: (
            (79, 3, 202, 248),
            (44, 4, 186, 248),
            (43, 4, 185, 248),
            (48, 4, 185, 248),
            (38, 4, 185, 249),
            (45, 4, 185, 248),
            (65, 4, 183, 248),
            (58, 3, 177, 248),
        ),
        6: (
            (79, 3, 202, 248),
            (44, 4, 186, 248),
            (43, 4, 185, 248),
            (48, 4, 185, 248),
            (38, 4, 185, 249),
            (45, 4, 185, 248),
            (65, 4, 184, 248),
            (58, 3, 177, 248),
        ),
        7: (
            (78, 0, 194, 235),
            (58, 1, 213, 235),
            (61, 0, 218, 235),
            (61, 0, 216, 235),
            (59, 0, 215, 235),
            (57, 1, 199, 235),
            (57, 0, 175, 235),
            (57, 0, 175, 235),
        ),
    }
    STATE_FRAME_COUNTS = {
        PlayerState.IDLE: 1,
        PlayerState.MOVE: 8,
        PlayerState.INTERACT: 8,
        PlayerState.DEAD: 8,
    }
    SPRITE_SHEET_WIDTH = 2048
    SPRITE_SHEET_HEIGHT = 8172
    SPRITE_SHEET_PATH = (
        Path(__file__).parents[2] / "assets" / "EchoLoop_character_sheet.png"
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

            self._move(movement_x, movement_y)

        self._update_animation_state(is_moving, delta_time)

    def _move(self, movement_x: float, movement_y: float) -> None:
        """Move with wall sliding and keep the collision bounds inside the map."""
        if self._can_move_to(self.x + movement_x, self.y):
            self.x += movement_x
        if self._can_move_to(self.x, self.y + movement_y):
            self.y += movement_y

        half_width = self.COLLISION_WIDTH / 2
        half_height = self.COLLISION_HEIGHT / 2
        self.x = max(half_width, min(self.x, self._canvas_width - half_width))
        minimum_y = half_height - self.COLLISION_VERTICAL_OFFSET
        maximum_y = self._canvas_height - half_height - self.COLLISION_VERTICAL_OFFSET
        self.y = max(minimum_y, min(self.y, maximum_y))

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

        left, right, bottom, top = self._collision_bounds(x, y)
        return not any(
            self._is_solid_at(corner_x, corner_y)
            for corner_x in (left, right)
            for corner_y in (bottom, top)
        )

    def _collision_bounds(
        self, x: float, y: float
    ) -> tuple[float, float, float, float]:
        """Return the foot-aligned collision rectangle edges."""
        half_width = self.COLLISION_WIDTH / 2
        half_height = self.COLLISION_HEIGHT / 2
        collision_center_y = y + self.COLLISION_VERTICAL_OFFSET
        return (
            x - half_width,
            x + half_width,
            collision_center_y - half_height,
            collision_center_y + half_height,
        )

    @property
    def collision_bounds(self) -> tuple[float, float, float, float]:
        """Return the current collision bounds as left, right, bottom, top."""
        return self._collision_bounds(self.x, self.y)

    def overlaps(self, bounds: tuple[float, float, float, float]) -> bool:
        """Return whether the actor touches another collision rectangle."""
        left, right, bottom, top = self.collision_bounds
        other_left, other_right, other_bottom, other_top = bounds
        return (
            left <= other_right and right >= other_left
            and bottom <= other_top and top >= other_bottom
        )

    def _sprite_source_rect(self) -> tuple[int, int, int, int]:
        """Return the current frame's source rectangle."""
        _, direction_count = self.STATE_ROW_RANGES[self.state]
        direction_row = min(self._direction_row(), direction_count - 1)
        frame_column = min(
            self._animation_frame,
            self.STATE_FRAME_COUNTS[self.state] - 1,
        )
        frame_bounds = self._sprite_frame_bounds(direction_row, frame_column)
        source_top = (
            self.STATE_TOP_OFFSETS[self.state]
            + direction_row * self.SPRITE_HEIGHT
            + frame_bounds[1]
        )
        source_bottom = self.SPRITE_SHEET_HEIGHT - source_top - (
            frame_bounds[3] - frame_bounds[1]
        )
        return (
            frame_column * self.SPRITE_WIDTH + frame_bounds[0],
            source_bottom,
            frame_bounds[2] - frame_bounds[0],
            frame_bounds[3] - frame_bounds[1],
        )

    def _direction_row(self) -> int:
        if self.state is PlayerState.IDLE:
            return self.IDLE_DIRECTION_ROWS.get(
                self.direction,
                self.DIRECTION_ROWS[self.direction],
            )
        return self.DIRECTION_ROWS[self.direction]

    def _sprite_frame_bounds(self, direction_row: int, frame_column: int) -> tuple[int, int, int, int]:
        if self.state is PlayerState.IDLE:
            return self.IDLE_FRAME_BOUNDS[direction_row]
        if self.state is PlayerState.MOVE and direction_row in self.MOVE_FRAME_BOUNDS:
            return self.MOVE_FRAME_BOUNDS[direction_row][frame_column]
        if (
            self.state is PlayerState.INTERACT
            and direction_row in self.INTERACT_FRAME_BOUNDS
        ):
            return self.INTERACT_FRAME_BOUNDS[direction_row][frame_column]
        return (0, 0, self.SPRITE_WIDTH, self.SPRITE_HEIGHT)

    def _sprite_destination_rect(
        self,
        screen_x: float,
        screen_y: float,
        frame_bounds: tuple[int, int, int, int],
        source_width: int,
        source_height: int,
    ) -> tuple[float, float, float, float]:
        """Return a frame destination with a shared floor baseline."""
        full_bounds = (0, 0, self.SPRITE_WIDTH, self.SPRITE_HEIGHT)
        if frame_bounds == full_bounds:
            return screen_x, screen_y, self.RENDER_SIZE, self.RENDER_SIZE

        destination_bottom = screen_y + self.RENDER_SIZE / 2
        destination_height = self.RENDER_SIZE
        destination_width = source_width * destination_height / source_height
        return (
            screen_x,
            destination_bottom - destination_height / 2,
            destination_width,
            destination_height,
        )

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the current state, direction, and animation frame."""
        if self._sprite_sheet is None:
            self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))

        source_left, source_bottom, source_width, source_height = self._sprite_source_rect()
        direction_row = min(self._direction_row(), self.STATE_ROW_RANGES[self.state][1] - 1)
        frame_bounds = self._sprite_frame_bounds(direction_row, self._animation_frame)
        screen_x, screen_y = (
            camera.world_to_screen(self.x, self.y)
            if camera is not None
            else (self.x, self.y)
        )
        (
            destination_x,
            destination_y,
            destination_width,
            destination_height,
        ) = self._sprite_destination_rect(
            screen_x,
            screen_y,
            frame_bounds,
            source_width,
            source_height,
        )
        self._sprite_sheet.clip_composite_draw(
            source_left,
            source_bottom,
            source_width,
            source_height,
            0,
            "none",
            destination_x,
            destination_y,
            destination_width,
            destination_height,
        )
