"""Stage 1 objective state."""

from __future__ import annotations

import math

from camera import Camera
from entities.player import Player
from stages.tile_map import TileMap


class Stage1:
    """Track key collection and exit completion for the first stage."""

    INTERACTION_RADIUS = 18.0

    def __init__(self, tile_map: TileMap) -> None:
        self.tile_map = tile_map
        self.has_key = False
        self.is_complete = False
        switches = tile_map._find_tiles(tile_map.SWITCH)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != 1 or len(doors) != 1:
            raise ValueError("Stage 1 must contain exactly one switch and door.")
        self.switch_position = switches[0]
        self.door_position = doors[0]
        self.door_open = False

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        """Collect the key and complete the stage at the unlocked exit."""
        self.tile_map.update(delta_time)
        self.door_open = player.is_interacting and self._near_tile(
            player, self.switch_position
        )
        if not self.has_key and self._near_tile(player, self.tile_map.key_position):
            self.has_key = True

        if self.has_key and self._near_tile(player, self.tile_map.exit_position):
            self.is_complete = True

    def _near_tile(self, player: Player, tile: tuple[int, int]) -> bool:
        target_x, target_y = self.tile_map.position_for_tile(tile)
        return math.hypot(player.x - target_x, player.y - target_y) <= self.INTERACTION_RADIUS

    def draw(self, camera: Camera | None = None) -> None:
        """Draw stage 1 with its current objective state."""
        self.tile_map.draw(
            key_collected=self.has_key,
            exit_unlocked=self.has_key,
            door_open=self.door_open,
            switch_active=self.door_open,
            camera=camera,
        )
