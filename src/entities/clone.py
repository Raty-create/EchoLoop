"""Echo clone that replays a recorded input sequence."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from enum import Enum, auto

from entities.player import Player, PlayerState
from perspective import PerspectiveView
from systems.chase_navigation import Cell, ChaseNavigation, Point
from systems.collision import AABB
from systems.input_recorder import LOGIC_FPS, Recording


class CloneState(Enum):
    """Gameplay states an echo clone can enter."""

    REPLAY = auto()
    WARNING = auto()
    CHASE = auto()
    DEAD = auto()
    REMOVED = auto()


class Clone(Player):
    """A player copy driven by a fixed-frame recording."""

    CHASE_SPEED_RATIO = 0.7
    REPATH_SECONDS = 0.18
    WARNING_FRAMES = int(LOGIC_FPS)
    REPLAY_TINT = (108, 171, 255)
    CHASE_TINT = (255, 98, 108)
    REPLAY_ALPHA = 158
    CHASE_ALPHA = 178
    WARNING_ALPHA = 85
    DEATH_POSE_SECONDS = Player.STATE_FRAME_COUNTS[PlayerState.DEAD] / Player.FALL_FPS
    DEATH_FADE_SECONDS = 0.25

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
        # True only on the tick the echo turns red; read by presentation code.
        self.just_awakened = False
        self._awakening_frame = round(recording.awakening_seconds * LOGIC_FPS)
        self._elapsed_frames = 0
        self._replay_frame = 0
        self._death_elapsed = 0.0
        self._awakened_on_death = False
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
        self.just_awakened = False
        if self.clone_state is CloneState.REMOVED:
            return False
        if self.clone_state is CloneState.DEAD:
            super().update(delta_time)
            self._death_elapsed += delta_time
            if self._death_elapsed + 1e-9 >= self.DEATH_POSE_SECONDS + self.DEATH_FADE_SECONDS:
                self.remove()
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
            self.just_awakened = True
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

    def set_dead(self) -> None:
        """Stop playback or pursuit and start the direction-specific fall."""
        if self.clone_state in (CloneState.DEAD, CloneState.REMOVED):
            return
        self._awakened_on_death = self.clone_state is CloneState.CHASE
        super().set_dead()
        self.clone_state = CloneState.DEAD

    def remove(self) -> None:
        """Remove the echo from rendering and updates."""
        self.clone_state = CloneState.REMOVED

    def draw(self, camera: PerspectiveView) -> None:
        """Tint the player sprite by echo state and pulse its alpha during the warning."""
        if self.clone_state is CloneState.REMOVED:
            return
        flicker = (
            self.clone_state is CloneState.WARNING
            and (self._awakening_frame - self._elapsed_frames) // 6 % 2 == 1
        )
        if self.clone_state is CloneState.CHASE or self._awakened_on_death:
            tint, alpha = self.CHASE_TINT, self.CHASE_ALPHA
        else:
            tint = self.REPLAY_TINT
            alpha = self.WARNING_ALPHA if flicker else self.REPLAY_ALPHA
        fade = max(0.0, self._death_elapsed - self.DEATH_POSE_SECONDS) / self.DEATH_FADE_SECONDS
        visibility = 1 - fade
        super().draw(camera, tint=tint, alpha=round(alpha * visibility), shadow_visibility=visibility)
