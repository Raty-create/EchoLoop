"""A floor hazard that catches players and echoes."""

from __future__ import annotations

import pico2d

from camera import Camera
from entities.player import Player
from lab_art import LAB_OBJECTS_PATH, draw_lab_object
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
            self._sprite = pico2d.load_image(str(LAB_OBJECTS_PATH))
        x, y = camera.world_to_screen(self.x, self.y) if camera else (self.x, self.y)
        draw_lab_object(self._sprite, self.OBJECT_TILE, x, y, self.tile_size)
