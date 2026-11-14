"""Stage 2 objective state."""

from __future__ import annotations

import math

from camera import Camera
from entities.player import Player
from stages.tile_map import TileMap


class Stage2:
    """Track the key, switch, door, and exit for stage 2."""

    INTERACTION_RADIUS = 18.0

    def __init__(self, tile_map: TileMap) -> None:
        self.tile_map = tile_map
        self.has_key = False
        self.is_complete = False
        switches = tile_map._find_tiles(tile_map.SWITCH)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != 1 or len(doors) != 1:
            raise ValueError("Stage 2 must contain exactly one switch and door.")
        self.switch_position = switches[0]
        self.door_position = doors[0]
        self.door_open = False

    def update(
        self,
        player: Player,
        switch_active: bool = False,
        delta_time: float = 1.0 / 60.0,
    ) -> None:
        """Update stage objectives using the current switch activation state."""
        self.tile_map.update(delta_time)
        self.door_open = switch_active
        if not self.has_key and self._near_tile(player, self.tile_map.key_position):
            self.has_key = True

        if self.has_key and self._near_tile(player, self.tile_map.exit_position):
            self.is_complete = True

    def switch_active_for(self, player: Player) -> bool:
        """Return whether the player is holding the switch interaction."""
        return player.is_interacting and self._near_tile(player, self.switch_position)

    def _near_tile(self, player: Player, tile: tuple[int, int]) -> bool:
        target_x, target_y = self.tile_map.position_for_tile(tile)
        return math.hypot(player.x - target_x, player.y - target_y) <= self.INTERACTION_RADIUS

    def draw(self, camera: Camera | None = None) -> None:
        """Draw stage 2 with its current objective state."""
        self.tile_map.draw(
            key_collected=self.has_key,
            exit_unlocked=self.has_key,
            door_open=self.door_open,
            switch_active=self.door_open,
            camera=camera,
        )
