"""Player entity and keyboard movement."""

from __future__ import annotations

import math
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from perspective import PerspectiveView
from systems.collision import AABB, centered_bounds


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
    IDLE_FPS = 8.0
    WALK_FPS = 60.0
    SETTLE_FPS = 30.0
    INTERACT_FPS = 36.0
    FALL_FPS = 30.0
    SETTLE_FRAMES = 2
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
    SPRITE_CELL = 128
    SPRITE_GROUND = (64, 12)
    SPRITE_ROWS = 20
    SPRITE_COLUMNS = 32
    SPRITE_STATE_ROWS = {
        PlayerState.IDLE: 0,
        PlayerState.MOVE: 4,
        PlayerState.INTERACT: 12,
        PlayerState.DEAD: 16,
    }
    STATE_FRAME_COUNTS = {
        PlayerState.IDLE: 8,
        PlayerState.MOVE: 32,
        PlayerState.INTERACT: 12,
        PlayerState.DEAD: 16,
    }
    SPRITE_SHEET_PATH = Path(__file__).parents[2] / "assets" / "echoloop_technician_sheet.png"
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
        intersects_solid: Callable[[AABB], bool] | None = None,
    ) -> None:
        self.x = x
        self.y = y
        self._canvas_width = canvas_width
        self._canvas_height = canvas_height
        self._intersects_solid = intersects_solid
        self._pressed_keys: set[int] = set()
        self.is_interacting = False
        self.state = PlayerState.IDLE
        self.direction = PlayerDirection.DOWN
        self._animation_frame = 0
        self._animation_time = 0.0
        self._animation_state = PlayerState.IDLE
        self._press_contact_pending = False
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

    @property
    def pressing_plate(self) -> bool:
        """Whether the displayed pose is the foot-press or its recovery."""
        return self._animation_state is PlayerState.INTERACT

    @property
    def shadow_step(self) -> tuple[float, float]:
        """Foot displacement synchronized to the character's walk cycle."""
        if self.pressing_plate:
            progress = self._animation_frame / (self.STATE_FRAME_COUNTS[PlayerState.INTERACT] - 1)
            swing = math.sin(progress * math.pi / 2)
        elif self._animation_state is PlayerState.MOVE:
            frame = self._animation_frame + self._animation_time * self.WALK_FPS
            swing = math.sin(math.tau * frame / self.STATE_FRAME_COUNTS[PlayerState.MOVE])
        else:
            return 0.0, 0.0
        angle = -math.pi / 2 - self.direction.value * math.tau / 8
        distance = swing * self.RENDER_SIZE / 10
        return distance * math.cos(angle), distance * math.sin(angle)

    def move_to(self, x: float, y: float) -> None:
        """Teleport the player, used when a new stage round starts."""
        self.x = x
        self.y = y

    def enter_map(self, x: float, y: float, width: int, height: int, *, keep_input: bool = False) -> None:
        """Move to a floor entrance and update the movement bounds."""
        self.move_to(x, y)
        self._canvas_width, self._canvas_height = width, height
        if not keep_input:
            self._pressed_keys.clear()
            self.is_interacting = False

    def walk_scripted_to(self, x: float, y: float, delta_time: float) -> None:
        """Animate movement controlled by a scene, such as a stair transition."""
        dx, dy = x - self.x, y - self.y
        moving = bool(dx or dy)
        if moving:
            self._update_direction((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
        self.is_interacting = False
        self.move_to(x, y)
        self._update_animation_state(moving, delta_time)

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
        previous_position = self.x, self.y
        if is_moving:
            self._update_direction(horizontal, vertical)

            direction_length = math.hypot(horizontal, vertical)
            movement_x = horizontal / direction_length * self.SPEED * delta_time
            movement_y = vertical / direction_length * self.SPEED * delta_time

            self._move(movement_x, movement_y)

        self._update_animation_state(previous_position != (self.x, self.y), delta_time)

    def _move(self, movement_x: float, movement_y: float) -> None:
        """Move with wall sliding and keep the collision bounds inside the map."""
        if movement_x and self._can_move_to(self.x + movement_x, self.y):
            self.x += movement_x
        if movement_y and self._can_move_to(self.x, self.y + movement_y):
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
        elif is_moving:
            self.state = PlayerState.INTERACT if self.is_interacting else PlayerState.MOVE
            animation_state = PlayerState.MOVE
        elif self.is_interacting or (
            self.pressing_plate and (self._animation_frame > 0 or self._press_contact_pending)
        ):
            self.state = PlayerState.INTERACT if self.is_interacting else PlayerState.IDLE
            animation_state = PlayerState.INTERACT
        else:
            self.state = PlayerState.IDLE
            animation_state = PlayerState.IDLE

        frame_count = self.STATE_FRAME_COUNTS[animation_state]
        if self._animation_state is not animation_state:
            self._press_contact_pending = False
            if (animation_state is PlayerState.IDLE and self.SETTLE_FRAMES
                    and self._animation_state is PlayerState.MOVE):
                # The idle row also contains a short recovery from each walk key pose.
                stride_section = ((self._animation_frame + 4) // 8) % 4
                self._animation_frame = frame_count + stride_section * self.SETTLE_FRAMES
            else:
                self._animation_frame = 0
            self._animation_time = 0.0
            self._animation_state = animation_state

        if animation_state is PlayerState.IDLE and self._animation_frame >= frame_count:
            self._advance_settle(delta_time)
            return

        fps = {
            PlayerState.IDLE: self.IDLE_FPS,
            PlayerState.MOVE: self.WALK_FPS,
            PlayerState.INTERACT: self.INTERACT_FPS,
            PlayerState.DEAD: self.FALL_FPS,
        }[animation_state]
        self._animation_time += delta_time
        steps = int((self._animation_time + 1e-12) * fps)
        self._animation_time = max(0.0, self._animation_time - steps / fps)
        if animation_state is PlayerState.INTERACT and self.is_interacting:
            self._press_contact_pending = self._animation_frame < frame_count - 1
        releasing = not (self.is_interacting or self._press_contact_pending)
        if animation_state is PlayerState.INTERACT and releasing:
            self._animation_frame = max(0, self._animation_frame - steps)
        elif animation_state in (PlayerState.INTERACT, PlayerState.DEAD):
            self._animation_frame = min(frame_count - 1, self._animation_frame + steps)
            if animation_state is PlayerState.INTERACT and self._animation_frame == frame_count - 1:
                self._press_contact_pending = False
        else:
            self._animation_frame = (self._animation_frame + steps) % frame_count

    def _advance_settle(self, delta_time: float) -> None:
        """Finish the last step before entering the breathing loop."""
        self._animation_time += delta_time
        steps = int((self._animation_time + 1e-12) * self.SETTLE_FPS)
        self._animation_time = max(0.0, self._animation_time - steps / self.SETTLE_FPS)
        first = self.STATE_FRAME_COUNTS[PlayerState.IDLE]
        elapsed = (self._animation_frame - first) % self.SETTLE_FRAMES
        if elapsed + steps >= self.SETTLE_FRAMES:
            self._animation_frame = 0
        else:
            self._animation_frame += steps

    def _can_move_to(self, x: float, y: float) -> bool:
        """Return whether the actor's proposed AABB avoids solid tiles."""
        return self._intersects_solid is None or not self._intersects_solid(
            self._collision_bounds(x, y)
        )

    def _collision_bounds(
        self, x: float, y: float
    ) -> AABB:
        """Return the foot-aligned collision rectangle edges."""
        return centered_bounds(
            x, y + self.SPRITE_FOOT_OFFSET,
            self.COLLISION_WIDTH / 2, self.COLLISION_HEIGHT / 2,
        )

    @property
    def collision_bounds(self) -> AABB:
        """Return the current collision bounds as left, right, bottom, top."""
        return self._collision_bounds(self.x, self.y)

    def overlaps(self, bounds: AABB) -> bool:
        """Return whether the actor touches another collision rectangle."""
        left, right, bottom, top = self.collision_bounds
        other_left, other_right, other_bottom, other_top = bounds
        return (
            left <= other_right and right >= other_left
            and bottom <= other_top and top >= other_bottom
        )

    def _sprite_source_rect(self) -> tuple[int, int, int, int]:
        """Return the current frame in pico2d's bottom-left texture coordinates."""
        size = self.SPRITE_CELL
        slots = 32 if self._animation_state is PlayerState.MOVE else 16
        index = self.DIRECTION_ROWS[self.direction] * slots + self._animation_frame
        row, column = divmod(index, self.SPRITE_COLUMNS)
        row += self.SPRITE_STATE_ROWS[self._animation_state]
        return column * size, (self.SPRITE_ROWS - row - 1) * size, size, size

    def _sprite_destination_rect(
        self,
        ground: tuple[int, int],
        source_width: int,
        source_height: int,
    ) -> tuple[float, float, float, float]:
        """Register this frame to the shared shadow anchor."""
        return self._anchored_sprite_rect(
            ground, (source_width, source_height), self.SPRITE_GROUND, 0.5,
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
            self._shadow.opacify(0.34)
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
        destination = self._sprite_destination_rect(
            ground,
            source_width,
            source_height,
        )
        if isinstance(camera, PerspectiveView):
            camera.draw_billboard(self._sprite_sheet,
                                  (source_left, source_bottom, source_width, source_height),
                                  ground, destination)
            return
        self._sprite_sheet.clip_composite_draw(
            source_left,
            source_bottom,
            source_width,
            source_height,
            0,
            "none",
            *destination,
        )
