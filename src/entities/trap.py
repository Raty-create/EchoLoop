"""A floor hazard that catches players and echoes."""

from __future__ import annotations

import pico2d

from camera import Camera
from entities.player import Player
from lab_art import LAB_OBJECTS_PATH, draw_lab_object
from lab_depth import LabModel
from perspective import PerspectiveView
from surface_geometry import draw_surface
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
        if isinstance(camera, PerspectiveView):
            self._draw_raised(camera)
            return
        if self._sprite is None:
            self._sprite = pico2d.load_image(str(LAB_OBJECTS_PATH))
        x, y = camera.world_to_screen(self.x, self.y) if camera else (self.x, self.y)
        draw_lab_object(self._sprite, self.OBJECT_TILE, x, y, self.tile_size)

    def _draw_raised(self, camera: PerspectiveView) -> None:
        model = LabModel(*camera.world_to_screen(self.x, self.y), self.tile_size / 40, camera)
        model.block(-15, -15, 15, 15, 0, 3, (103, 110, 108), (51, 63, 66), (75, 84, 84))
        model.panel(-13, 13, 1, 3, -15, (191, 130, 76))
        for y in (8, 0, -8):
            for x in (-8, 0, 8):
                peak = model.point(x, y, 14)
                a, b = model.point(x - 3, y - 3, 3), model.point(x + 3, y - 3, 3)
                if camera.eye_on_plane[0] <= model.x:
                    side = (model.point(x - 3, y + 3, 3), a)
                else:
                    side = (b, model.point(x + 3, y + 3, 3))
                draw_surface((*side, peak, peak), (103, 123, 124))
                draw_surface((a, b, peak, peak), (173, 192, 184))
