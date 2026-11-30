"""Presentation-only camera beat that shows a door the first time it opens.

The main loop holds every logic tick while the beat runs, exactly like a
hit-stop, so recordings and replays stay frame-aligned. The door leaf drawn on
screen follows a separate display fraction and never touches the stage's own
door or barrier state.
"""

from __future__ import annotations

from effects import Effects

Tile = tuple[int, int]
Point = tuple[float, float]


class DoorCinematic:
    """Pan to a newly opening door, rumble while it opens, then pan back."""

    PAN_SECONDS = 0.38
    OPEN_SECONDS = 0.55
    HOLD_SECONDS = 0.22
    RETURN_SECONDS = 0.38

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget every door; used when a different stage loads."""
        self._seen: set[Tile] = set()
        self.restart()

    def restart(self) -> None:
        """Drop the running beat but remember doors already shown this stage."""
        self._previous: dict[Tile, float] = {}
        self._held: dict[Tile, float] = {}
        self._tile: Tile | None = None
        self._target: Point = (0.0, 0.0)
        self._elapsed = 0.0

    @property
    def active(self) -> bool:
        return self._tile is not None

    @property
    def total_seconds(self) -> float:
        return self.PAN_SECONDS + self.OPEN_SECONDS + self.HOLD_SECONDS + self.RETURN_SECONDS

    def observe(self, fractions: dict[Tile, float], positions: dict[Tile, Point], enabled: bool) -> None:
        """Start a beat for a door that just began opening for the first time."""
        for tile, fraction in fractions.items():
            previous = self._previous.get(tile, 0.0)
            held = self._held.get(tile)
            # Keep showing the fully opened leaf until the real door catches up,
            # or let it go as soon as the door starts to close again.
            if held is not None and (fraction >= held or fraction < previous):
                del self._held[tile]
            if (self._tile is None and previous <= 0.0 < fraction and tile not in self._seen):
                self._seen.add(tile)
                if enabled:
                    self._tile = tile
                    self._target = positions[tile]
                    self._elapsed = 0.0
        self._previous = dict(fractions)

    def update(self, delta_time: float, player: Point, effects: Effects) -> Point:
        """Advance the beat and return the point the camera should follow."""
        start_open = self.PAN_SECONDS
        if self._elapsed < start_open <= self._elapsed + delta_time:
            effects.shake(0.42, self.OPEN_SECONDS)
        self._elapsed += delta_time
        if self._elapsed >= self.total_seconds - 1e-9:
            self._held[self._tile] = 1.0
            self._tile = None
            return player
        if self._elapsed >= self.total_seconds - self.RETURN_SECONDS:
            return player
        return self._target

    def display_fractions(self) -> dict[Tile, float]:
        """Return door leaf fractions that replace the logical ones while drawing."""
        overrides = dict(self._held)
        if self._tile is not None:
            progress = min(1.0, max(0.0, (self._elapsed - self.PAN_SECONDS) / self.OPEN_SECONDS))
            overrides[self._tile] = progress * progress * (3 - 2 * progress)
        return overrides
