"""Camera that follows a target inside the stage bounds."""

from __future__ import annotations

from copy import copy
from math import expm1, hypot


class Camera:
    """Track a target with a damped, movement-driven look-ahead."""

    LOOK_AHEAD_SECONDS = 0.38
    MAX_LEAD = 92.0
    FOLLOW_RATE = 11.0
    LEAD_RATE = 9.0
    RETURN_RATE = 6.0
    TELEPORT_DISTANCE = 100.0

    def __init__(
        self,
        viewport_width: int,
        viewport_height: int,
        world_width: int,
        world_height: int,
        *,
        top_inset: int = 0,
    ) -> None:
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.world_width = world_width
        self.world_height = world_height
        self.top_inset = top_inset
        self.x = 0.0
        self.y = 0.0
        self.tracked_x = 0.0
        self._target: tuple[float, float] | None = None
        self._lead_x = 0.0
        self._lead_y = 0.0

    def follow(self, target_x: float, target_y: float) -> None:
        """Recenter immediately when starting or resetting a scene."""
        self._target = target_x, target_y
        self._lead_x = self._lead_y = 0.0
        self.tracked_x = target_x
        self.x, self.y = self._origin(target_x, target_y)

    def track(self, target_x: float, target_y: float, delta_time: float, *, look_ahead: bool = True) -> None:
        """Pan using actual motion so a blocked player does not pull the view."""
        if self._target is None:
            self.follow(target_x, target_y)
            return
        if delta_time <= 0:
            return
        dx, dy = target_x - self._target[0], target_y - self._target[1]
        distance = hypot(dx, dy)
        if look_ahead and distance > self.TELEPORT_DISTANCE:
            self.follow(target_x, target_y)
            return
        self._target = target_x, target_y

        lead_x, lead_y = 0.0, 0.0
        if look_ahead and distance:
            gain = min(self.LOOK_AHEAD_SECONDS / delta_time, self.MAX_LEAD / distance)
            lead_x, lead_y = dx * gain, dy * gain * 0.78
        rate = self.LEAD_RATE if lead_x or lead_y else self.RETURN_RATE
        self._lead_x = self._ease(self._lead_x, lead_x, rate, delta_time)
        self._lead_y = self._ease(self._lead_y, lead_y, rate, delta_time)

        lead_target_x = target_x + self._lead_x
        self.tracked_x = self._ease(self.tracked_x, lead_target_x, self.FOLLOW_RATE, delta_time)
        goal_x, goal_y = self._origin(lead_target_x, target_y + self._lead_y)
        self.x = self._ease(self.x, goal_x, self.FOLLOW_RATE, delta_time)
        self.y = self._ease(self.y, goal_y, self.FOLLOW_RATE, delta_time)

    def _origin(self, target_x: float, target_y: float) -> tuple[float, float]:
        x = self._clamp(
            target_x - self.viewport_width / 2,
            0.0,
            max(0.0, self.world_width - self.viewport_width),
        )
        y = self._clamp(
            target_y - self.playfield_height / 2,
            0.0,
            max(0.0, self.world_height - self.playfield_height),
        )
        return x, y

    @property
    def playfield_height(self) -> int:
        return self.viewport_height - self.top_inset

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Convert a world position to a screen position."""
        # Keep the camera translation on whole pixels for all world layers.
        return x - round(self.x), y - round(self.y)

    def raised_point(self, x: float, y: float, height: float) -> tuple[float, float]:
        """Place an elevated surface above its ground-plane coordinates."""
        return x, y + height * 0.72

    def local_view(self, origin_x: float, origin_y: float) -> Camera:
        """Keep the projection and viewport while drawing a local world layer."""
        view = copy(self)
        view.x -= origin_x
        view.y -= origin_y
        return view

    def set_viewport(self, width: int, height: int) -> None:
        """Reframe the tracked target for the new viewport."""
        self.viewport_width = width
        self.viewport_height = height
        if self._target is not None:
            self.follow(*self._target)

    @staticmethod
    def _ease(value: float, target: float, rate: float, delta_time: float) -> float:
        if abs(target - value) < 0.15:
            return target
        return value + (target - value) * -expm1(-rate * delta_time)

    @staticmethod
    def _clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(value, maximum))
