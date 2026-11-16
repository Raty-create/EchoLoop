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

    COLLISION_WIDTH = 28
    COLLISION_HEIGHT = 16
    RENDER_SIZE = 48
    SPRITE_FOOT_OFFSET = -RENDER_SIZE / 2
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
    # Each frame stores its center and floor line inside the source cell.
    # The center follows the head for upright poses and the body for falls.
    SPRITE_LAYOUTS = {
        PlayerState.IDLE: (
            SPRITE_LEFT_COLUMNS, SPRITE_TOP_ROWS,
            (
                ((40, 6),),
                ((39.5, 5),),
                ((40, 6),),
                ((38, 5),),
                ((39.5, 7),),
                ((38, 5),),
                ((38, 6),),
                ((38, 8),),
            ),
        ),
        PlayerState.MOVE: (
            SPRITE_RIGHT_COLUMNS, SPRITE_TOP_ROWS,
            (
                ((42.5, 5), (38, 1), (38.5, 4), (37, 2), (34.5, 2), (33.5, 3), (35, 2), (35, 5)),
                ((45, 5), (41, 5), (43, 5), (42.5, 5), (39.5, 4), (40, 5), (40.5, 5), (39.5, 5)),
                ((47, 6), (43.5, 6), (45.5, 6), (43.5, 6), (45, 7), (44.5, 7), (43, 9), (42.5, 6)),
                ((41, 6), (38.5, 4), (38, 4), (34.5, 3), (34, 4), (34.5, 5), (34, 4), (35, 4)),
                ((41.5, 6), (37, 5), (38.5, 5), (37, 5), (35, 5), (35.5, 6), (35, 5), (36, 5)),
                ((41, 6), (33.5, 5), (35.5, 5), (32, 5), (31, 5), (31, 5), (30.5, 6), (30.5, 5)),
                ((36, 6), (31.5, 6), (31.5, 8), (29, 5), (28.5, 8), (28.5, 8), (28.5, 6), (29, 5)),
                ((38.5, 5), (34.5, 7), (34.5, 8), (30.5, 7), (27.5, 7), (31.5, 7), (31, 8), (30.5, 7)),
            ),
        ),
        PlayerState.INTERACT: (
            SPRITE_LEFT_COLUMNS, SPRITE_BOTTOM_ROWS,
            (
                ((37.5, 4), (37.5, 4), (35.5, 4), (35, 4), (32.5, 4), (33.5, 4), (33.5, 4), (32.5, 4)),
                ((39.5, 5), (40.5, 5), (37, 5), (37, 5), (35, 5), (35, 5), (35.5, 5), (36, 5)),
                ((40, 7), (41.5, 7), (39.5, 7), (43, 7), (41.5, 7), (38, 7), (38.5, 7), (38.5, 7)),
                ((39.5, 5), (39.5, 5), (37, 5), (40, 5), (39, 5), (35.5, 5), (35.5, 5), (35.5, 5)),
                ((38, 5), (37.5, 5), (35, 5), (40, 5), (38.5, 5), (34, 5), (34.5, 5), (35, 5)),
                ((36.5, 5), (36.5, 5), (34.5, 6), (34, 5), (37.5, 5), (33, 5), (34.5, 5), (36, 6)),
                ((34, 7), (36.5, 7), (35, 7), (34.5, 7), (32, 7), (33.5, 7), (34, 7), (35, 7)),
                ((35.5, 4), (37, 6), (35, 6), (35, 6), (34, 7), (34, 7), (34.5, 7), (34.5, 7)),
            ),
        ),
        PlayerState.DEAD: (
            SPRITE_RIGHT_COLUMNS, SPRITE_BOTTOM_ROWS,
            (
                ((38.5, 4), (36.5, 7), (35.5, 7), (33.5, 6), (32.5, 5), (33.5, 5), (36, 6), (37, 6)),
                ((39, 6), (36, 6), (37.5, 7), (37, 7), (38.5, 7), (38.5, 7), (38, 6), (38, 7)),
                ((43, 7), (38, 8), (39.5, 9), (38.5, 9), (38, 8), (38.5, 8), (38, 7), (37, 6)),
                ((40, 5), (36.5, 6), (37, 7), (37, 8), (37, 7), (36.5, 7), (36.5, 5), (37.5, 5)),
                ((39, 6), (37, 7), (38, 8), (35, 9), (32, 6), (32, 5), (33.5, 5), (36.5, 5)),
                ((39.5, 6), (37.5, 6), (43, 7), (41.5, 7), (40.5, 4), (42, 4), (40.5, 5), (39, 5)),
                ((36.5, 5), (39, 6), (45, 5), (44.5, 5), (43.5, 3), (43, 3), (41, 3), (41, 3)),
                ((36, 10), (35.5, 9), (38.5, 9), (38.5, 10), (38.5, 10), (39, 9), (38.5, 9), (39, 9)),
            ),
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
        minimum_y = half_height - self.SPRITE_FOOT_OFFSET
        maximum_y = self._canvas_height - half_height - self.SPRITE_FOOT_OFFSET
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
        # A box may touch a tile boundary without entering the neighboring tile.
        return not any(
            self._is_solid_at(corner_x, corner_y)
            for corner_x in (left, math.nextafter(right, left))
            for corner_y in (bottom, math.nextafter(top, bottom))
        )

    def _collision_bounds(
        self, x: float, y: float
    ) -> tuple[float, float, float, float]:
        """Return the foot-aligned collision rectangle edges."""
        half_width = self.COLLISION_WIDTH / 2
        half_height = self.COLLISION_HEIGHT / 2
        ground_y = y + self.SPRITE_FOOT_OFFSET
        return (
            x - half_width,
            x + half_width,
            ground_y - half_height,
            ground_y + half_height,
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

    def touches_circle(self, x: float, y: float, radius: float) -> bool:
        """Test contact between the actor's footprint and a circular trigger."""
        left, right, bottom, top = self.collision_bounds
        nearest_x = max(left, min(x, right))
        nearest_y = max(bottom, min(y, top))
        return math.hypot(nearest_x - x, nearest_y - y) <= radius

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
        ground: tuple[int, int],
        source_width: int,
        source_height: int,
    ) -> tuple[float, float, float, float]:
        """Register this frame to the shared shadow anchor."""
        _, _, anchors = self.SPRITE_LAYOUTS[self.state]
        anchor = anchors[self.DIRECTION_ROWS[self.direction]][self._animation_frame]
        scale = self.RENDER_SIZE / self.SPRITE_REFERENCE_HEIGHT
        return self._anchored_sprite_rect(
            ground, (source_width, source_height), anchor, scale,
        )

    @staticmethod
    def _anchored_sprite_rect(
        ground: tuple[int, int],
        source_size: tuple[int, int],
        anchor: tuple[float, float],
        scale: float,
    ) -> tuple[float, float, int, int]:
        """Snap the scaled pivot to the ground without independently rounding the draw rectangle."""
        source_width, source_height = source_size
        width = round(source_width * scale)
        height = round(source_height * scale)
        left = ground[0] - round(anchor[0] * width / source_width)
        bottom = ground[1] - round(anchor[1] * height / source_height)
        return left + width / 2, bottom + height / 2, width, height

    def _screen_ground(self, camera: Camera | None) -> tuple[int, int]:
        x, y = camera.world_to_screen(self.x, self.y) if camera else (self.x, self.y)
        return round(x), round(y + self.SPRITE_FOOT_OFFSET)

    def _draw_ground_shadow(self, ground: tuple[int, int]) -> None:
        if self._shadow is None:
            self._shadow = pico2d.load_image(str(self.SHADOW_PATH))
            sdl.SDL_SetTextureColorMod(self._shadow.texture, 28, 26, 42)
            self._shadow.opacify(0.56)
        self._shadow.clip_draw(
            *self.SHADOW_CROP,
            *ground,
            *self.SHADOW_SIZE,
        )

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the current state, direction, and animation frame."""
        if self._sprite_sheet is None:
            self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))

        source_left, source_bottom, source_width, source_height = self._sprite_source_rect()
        ground = self._screen_ground(camera)
        self._draw_ground_shadow(ground)
        (
            destination_x,
            destination_y,
            destination_width,
            destination_height,
        ) = self._sprite_destination_rect(
            ground,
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
