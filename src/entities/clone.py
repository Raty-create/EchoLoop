"""Echo clone that replays a recorded input sequence."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from enum import Enum, auto
from pathlib import Path

import pico2d

from camera import Camera
from perspective import PerspectiveView
from entities.player import Player, PlayerDirection, PlayerState
from systems.chase_navigation import Cell, ChaseNavigation, Point
from systems.collision import AABB
from systems.input_recorder import LOGIC_FPS, Recording


class CloneState(Enum):
    """Gameplay states an echo clone can enter."""

    REPLAY = auto()
    WARNING = auto()
    CHASE = auto()
    REMOVED = auto()


class Clone(Player):
    """A player copy driven by a fixed-frame recording."""

    SPRITE_SHEET_PATH = Path(__file__).parents[2] / "assets" / "clone_blue_sheet.png"
    CHASE_SHEET_PATH = SPRITE_SHEET_PATH.with_name("clone_red_sheet.png")
    CHASE_SPEED_RATIO = 0.7
    REPATH_SECONDS = 0.18
    WALK_FPS = 8.0
    SETTLE_FRAMES = 0
    WARNING_FRAMES = int(LOGIC_FPS)
    SPRITE_TILE_SIZE = 32
    # All rows have one transparent pixel below the boots. The side row is
    # half a pixel left of center before mirroring.
    SPRITE_ANCHOR_X = (16, 15.5, 16)
    STATE_FRAME_COUNTS = {**Player.STATE_FRAME_COUNTS, PlayerState.MOVE: 6}
    SPRITE_DIRECTIONS = {
        PlayerDirection.DOWN: (0, "none"),
        PlayerDirection.DOWN_LEFT: (0, "none"),
        PlayerDirection.DOWN_RIGHT: (0, "h"),
        PlayerDirection.LEFT: (1, "none"),
        PlayerDirection.RIGHT: (1, "h"),
        PlayerDirection.UP: (2, "none"),
        PlayerDirection.UP_LEFT: (2, "none"),
        PlayerDirection.UP_RIGHT: (2, "h"),
    }

    def __init__(
        self,
        recording: Recording,
        x: float,
        y: float,
        canvas_width: int,
        canvas_height: int,
        intersects_solid: Callable[[AABB], bool] | None = None,
        *,
        tile_size: int = 40,
        chase_hazards: tuple[AABB, ...] = (),
    ) -> None:
        super().__init__(x, y, canvas_width, canvas_height, intersects_solid)
        self.recording = recording
        self.clone_state = CloneState.REPLAY
        self._awakening_frame = round(recording.awakening_seconds * LOGIC_FPS)
        self._elapsed_frames = 0
        self._replay_frame = 0
        self._chase_sheet: pico2d.Image | None = None
        self._navigation = (ChaseNavigation(canvas_width, canvas_height, tile_size / 2,
                                            (self.COLLISION_WIDTH, self.COLLISION_HEIGHT),
                                            intersects_solid, chase_hazards)
                            if intersects_solid is not None else None)
        self._route: deque[Point] = deque()
        self._route_goal: Cell | None = None
        self._repath_after = 0.0
        self._final_interaction = bool(
            recording.frames and recording.frames[-1].interacting
        )

    @property
    def replay_frame(self) -> int:
        """Return the number of recorded frames already consumed."""
        return self._replay_frame

    @property
    def replay_finished(self) -> bool:
        return self._replay_frame >= len(self.recording.frames)

    @property
    def remaining_awakening_seconds(self) -> float:
        return (self._awakening_frame - self._elapsed_frames) / LOGIC_FPS

    def update(self, delta_time: float, target: Player | None = None) -> bool:
        """Advance one frame and return whether awakening just interrupted a held press."""
        if self.clone_state is CloneState.REMOVED:
            return False

        if self.clone_state is CloneState.CHASE:
            if target is not None:
                self._chase(target, delta_time)
            return False

        self._replay(delta_time)
        if target is None:
            return False

        self._elapsed_frames += 1
        if self._elapsed_frames == self._awakening_frame:
            held_press = self.is_interacting
            self.clone_state = CloneState.CHASE
            self.is_interacting = False
            self._update_animation_state(False, 0.0)
            return held_press
        elif self._elapsed_frames == self._awakening_frame - self.WARNING_FRAMES:
            self.clone_state = CloneState.WARNING
        return False

    def _replay(self, delta_time: float) -> None:
        if not self.replay_finished:
            frame = self.recording.frames[self._replay_frame]
            self._replay_frame += 1
            self.apply_input(frame.pressed_keys, frame.interacting, delta_time)
            return

        # Once playback ends the echo stops moving but keeps holding an
        # interaction that was active on the final frame. This lets a clone
        # keep a switch pressed while the player passes through the door.
        self.apply_input(frozenset(), self._final_interaction, delta_time)

    def _chase(self, target: Player, delta_time: float) -> None:
        start = self.x, self.y + self.SPRITE_FOOT_OFFSET
        goal = target.x, target.y + target.SPRITE_FOOT_OFFSET
        waypoint = self._chase_waypoint(start, goal, delta_time)
        if waypoint is None:
            self._update_animation_state(False, delta_time)
            return
        offset_x, offset_y = waypoint[0] - start[0], waypoint[1] - start[1]
        distance = math.hypot(offset_x, offset_y)
        if distance == 0:
            self._update_animation_state(False, delta_time)
            return

        facing = round(math.atan2(offset_y, offset_x) / (math.pi / 4)) * math.pi / 4
        self._update_direction(round(math.cos(facing)), round(math.sin(facing)))
        step = min(distance, self.SPEED * self.CHASE_SPEED_RATIO * delta_time)
        previous_position = self.x, self.y
        self._move(offset_x / distance * step, offset_y / distance * step)
        self._update_animation_state((self.x, self.y) != previous_position, delta_time)

    def _chase_waypoint(self, start: Point, goal: Point, delta_time: float) -> Point | None:
        navigation = self._navigation
        # A clear approach still lets the player lure the echo into a trap.
        if navigation is None or navigation.segment_clear(start, goal):
            self._route.clear()
            self._route_goal = None
            self._repath_after = 0.0
            return goal

        self._repath_after -= delta_time
        while self._route and math.dist(start, self._route[0]) < 1e-6:
            self._route.popleft()
        goal_cell = navigation.cell(goal)
        clear = bool(self._route) and navigation.segment_clear(start, self._route[0], avoid_hazards=True)
        if self._repath_after <= 0 and (not clear or goal_cell != self._route_goal):
            self._route = deque(navigation.route(start, goal))
            self._route_goal = goal_cell
            self._repath_after = self.REPATH_SECONDS
            while self._route and math.dist(start, self._route[0]) < 1e-6:
                self._route.popleft()
            clear = bool(self._route)
        if not clear:
            return None
        while len(self._route) > 1 and navigation.segment_clear(start, self._route[1], avoid_hazards=True):
            self._route.popleft()
        return self._route[0]

    def remove(self) -> None:
        """Remove the echo from play, returning its slot to the stage."""
        self.clone_state = CloneState.REMOVED

    def draw(self, camera: Camera | None = None) -> None:
        """Draw the compact blue or red echo sprite, flashing during the warning."""
        if self.clone_state is CloneState.REMOVED:
            return

        flashing_red = (
            self.clone_state is CloneState.WARNING
            and (self._awakening_frame - self._elapsed_frames) // 6 % 2 == 1
        )
        if self.clone_state is CloneState.CHASE or flashing_red:
            if self._chase_sheet is None:
                self._chase_sheet = pico2d.load_image(str(self.CHASE_SHEET_PATH))
            sheet = self._chase_sheet
        else:
            if self._sprite_sheet is None:
                self._sprite_sheet = pico2d.load_image(str(self.SPRITE_SHEET_PATH))
            sheet = self._sprite_sheet

        row, flip = self.SPRITE_DIRECTIONS[self.direction]
        if self.pressing_plate:
            # The compact echo sheet has lifted and planted boots in poses 4 and 2.
            frame = (0, 4, 2)[min(2, self._animation_frame // 4)]
        elif self._animation_state is PlayerState.MOVE:
            frame = self._animation_frame
        else:
            frame = 0
        ground = self._screen_ground(camera)
        self._draw_ground_shadow(ground)
        size = self.SPRITE_TILE_SIZE
        anchor_x = self.SPRITE_ANCHOR_X[row]
        if flip == "h":
            anchor_x = size - anchor_x
        destination = self._anchored_sprite_rect(
            ground, (size, size), (anchor_x, 1), self.RENDER_SIZE / size,
        )
        source = (frame * size, (3 - row) * size, size, size)
        if isinstance(camera, PerspectiveView):
            camera.draw_billboard(sheet, source, ground, destination, flip_horizontal=flip == "h")
        else:
            sheet.clip_composite_draw(*source, 0, flip, *destination)
