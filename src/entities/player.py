"""Player entity and keyboard movement."""

from __future__ import annotations

import math
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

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
    RENDER_SIZE = 48
    SPRITE_FOOT_OFFSET = -RENDER_SIZE / 2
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
    # Pixel boundaries measured between the frames in each sheet quadrant.
    SPRITE_LEFT_COLUMNS = (19, 94, 170, 244, 320, 394, 468, 542, 617)
    SPRITE_RIGHT_COLUMNS = (642, 721, 794, 870, 945, 1019, 1094, 1168, 1248)
    SPRITE_TOP_ROWS = (14, 96, 171, 249, 325, 405, 480, 558, 637)
    SPRITE_BOTTOM_ROWS = (651, 735, 810, 887, 965, 1041, 1116, 1191, 1261)
    # Layout entries contain column edges, row edges, and one foot line per row.
    SPRITE_LAYOUTS = {
        PlayerState.IDLE: (
            SPRITE_LEFT_COLUMNS, SPRITE_TOP_ROWS,
            (91, 166, 244, 321, 399, 476, 553, 630),
        ),
        PlayerState.MOVE: (
            SPRITE_RIGHT_COLUMNS, SPRITE_TOP_ROWS,
            (95, 167, 243, 321, 401, 475, 554, 633),
        ),
        PlayerState.INTERACT: (
            SPRITE_LEFT_COLUMNS, SPRITE_BOTTOM_ROWS,
            (732, 805, 881, 961, 1036, 1111, 1184, 1258),
        ),
        PlayerState.DEAD: (
            SPRITE_RIGHT_COLUMNS, SPRITE_BOTTOM_ROWS,
            (732, 805, 882, 961, 1037, 1112, 1189, 1254),
        ),
    }
    STATE_FRAME_COUNTS = {
        PlayerState.IDLE: 1,
        PlayerState.MOVE: 8,
        PlayerState.INTERACT: 8,
        PlayerState.DEAD: 8,
    }
    SPRITE_SHEET_HEIGHT = 1278
    SPRITE_REFERENCE_HEIGHT = 70
    SPRITE_SHEET_PATH = (
        Path(__file__).parents[2] / "assets" / "character_sprite_sheet.png"
    )
    SHADOW_PATH = SPRITE_SHEET_PATH.with_name("character_shadow.png")
    # Crop out the transparent padding in the generated PNG.
    SHADOW_CROP = (654, 259, 863, 208)
    SHADOW_SIZE = (36, 12)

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
        self._shadow: pico2d.Image | None = None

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
        if self.state is PlayerState.DEAD:
            self._update_animation_state(False, delta_time)
            return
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
        self.is_interacting = False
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
            next_frame = self._animation_frame + 1
            if animation_state is PlayerState.DEAD:
                self._animation_frame = min(next_frame, max_frame)
            else:
                self._animation_frame = next_frame % frame_count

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
        """Return the current frame in pico2d's bottom-left texture coordinates."""
        columns, rows, _ = self.SPRITE_LAYOUTS[self.state]
        row = self.DIRECTION_ROWS[self.direction]
        frame = self._animation_frame
        left, right = columns[frame], columns[frame + 1]
        top, bottom = rows[row], rows[row + 1]
        return left, self.SPRITE_SHEET_HEIGHT - bottom, right - left, bottom - top

    def _sprite_destination_rect(
        self,
        screen_x: float,
        screen_y: float,
        source_bottom: int,
        source_width: int,
        source_height: int,
    ) -> tuple[float, float, float, float]:
        """Keep the feet on the same floor line at a fixed scale."""
        _, _, baselines = self.SPRITE_LAYOUTS[self.state]
        baseline = baselines[self.DIRECTION_ROWS[self.direction]]
        baseline_in_crop = self.SPRITE_SHEET_HEIGHT - baseline - source_bottom
        scale = self.RENDER_SIZE / self.SPRITE_REFERENCE_HEIGHT
        floor_y = screen_y + self.SPRITE_FOOT_OFFSET
        return (
            screen_x,
            floor_y + (source_height / 2 - baseline_in_crop) * scale,
            source_width * scale,
            source_height * scale,
        )

    def _draw_ground_shadow(self, screen_x: float, screen_y: float) -> None:
        if self._shadow is None:
            self._shadow = pico2d.load_image(str(self.SHADOW_PATH))
            sdl.SDL_SetTextureColorMod(self._shadow.texture, 28, 26, 42)
            self._shadow.opacify(0.56)
        self._shadow.clip_draw(
            *self.SHADOW_CROP,
            screen_x + 2,
            screen_y + self.SPRITE_FOOT_OFFSET + 1,
            *self.SHADOW_SIZE,
        )

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the current state, direction, and animation frame."""
        if self._sprite_sheet is None:
            self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))

        source_left, source_bottom, source_width, source_height = self._sprite_source_rect()
        screen_x, screen_y = (
            camera.world_to_screen(self.x, self.y)
            if camera is not None
            else (self.x, self.y)
        )
        self._draw_ground_shadow(screen_x, screen_y)
        (
            destination_x,
            destination_y,
            destination_width,
            destination_height,
        ) = self._sprite_destination_rect(
            screen_x,
            screen_y,
            source_bottom,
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
