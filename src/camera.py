"""Camera that follows a target inside the stage bounds."""

from __future__ import annotations


class Camera:
    """Convert world coordinates to viewport coordinates."""

    def __init__(
        self,
        viewport_width: int,
        viewport_height: int,
        world_width: int,
        world_height: int,
    ) -> None:
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.world_width = world_width
        self.world_height = world_height
        self.x = 0.0
        self.y = 0.0

    def follow(self, target_x: float, target_y: float) -> None:
        """Center the target when possible and clamp to world edges."""
        self.x = self._clamp(
            target_x - self.viewport_width / 2,
            0.0,
            max(0.0, self.world_width - self.viewport_width),
        )
        self.y = self._clamp(
            target_y - self.viewport_height / 2,
            0.0,
            max(0.0, self.world_height - self.viewport_height),
        )

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Convert a world position to a screen position."""
        return x - self.x, y - self.y

    def set_viewport(self, width: int, height: int) -> None:
        """Update the viewport while keeping the current camera target position."""
        self.viewport_width = width
        self.viewport_height = height

    @staticmethod
    def _clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(value, maximum))
