"""A floor hazard that catches players and echoes."""

from __future__ import annotations

import pico2d

from camera import Camera
from entities.player import Player
from stages.tile_map import TileMap
from systems.collision import centered_bounds


class Trap:
    """Draw a spike tile and check contact against an actor's feet."""

    TILE = "T"
    OBJECT_TILE = 11
    HITBOX_SCALE = 0.7

    def __init__(self, x: float, y: float, tile_size: int) -> None:
        self.x = x
        self.y = y
        self.tile_size = tile_size
        half_size = tile_size * self.HITBOX_SCALE / 2
        self.bounds = centered_bounds(x, y, half_size, half_size)
        self._sprite: pico2d.Image | None = None

    def touches(self, actor: Player) -> bool:
        return actor.overlaps(self.bounds)

    def draw(self, camera: Camera | None = None) -> None:
        if self._sprite is None:
            self._sprite = pico2d.load_image(str(TileMap.OBJECT_TILESET_PATH))
        x, y = camera.world_to_screen(self.x, self.y) if camera else (self.x, self.y)
        source_size = TileMap.TILESET_TILE_SIZE
        self._sprite.clip_draw(
            self.OBJECT_TILE * source_size, 0, source_size, source_size,
            x, y, self.tile_size, self.tile_size,
        )
