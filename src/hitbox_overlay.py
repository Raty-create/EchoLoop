"""Draw the live collision and interaction bounds above the playfield."""

from __future__ import annotations

import math

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from entities.clone import CloneState
from entities.player import Player
from stages.maintenance import MaintenanceSector
from stages.stage1 import Stage1
from stages.stage2 import Stage2
from stages.stage3 import Stage3
from stages.stage4 import Stage4
from stages.stage6 import Stage6
from stages.tile_map import TileMap
from systems.collision import AABB

Color = tuple[int, int, int, int]

STRUCTURE_COLOR = (255, 190, 105, 152)
INTERACTION_COLOR = (148, 240, 146, 235)
PLAYER_COLOR = (106, 255, 236, 255)
CLONE_COLOR = (155, 162, 255, 255)
DANGER_COLOR = (255, 107, 117, 255)


def draw_hitboxes(stage: Stage1 | Stage2, player: Player, camera: Camera) -> None:
    """Show the stage's current solid tiles, trigger ranges, and actor hitboxes."""
    sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        door_open = stage.door_open if isinstance(stage, (Stage2, Stage3, Stage4)) else False
        _draw_solids(stage.tile_map, door_open, camera)
        for bounds in stage.tile_map.exit_solid_bounds:
            _draw_box(bounds, camera, STRUCTURE_COLOR)
        _draw_interactions(stage, camera)
        if isinstance(stage, MaintenanceSector):
            for bounds in stage.closed_gate_bounds:
                _draw_box(bounds, camera, STRUCTURE_COLOR)
            clones = ()
        elif isinstance(stage, Stage2):
            clones = stage.clones
        elif isinstance(stage, Stage4):
            for wall in stage.walls:
                _draw_box(wall.bounds, camera, STRUCTURE_COLOR)
            if isinstance(stage, Stage6):
                _draw_box(stage.trap.bounds, camera, DANGER_COLOR)
            clones = stage.clones
        elif isinstance(stage, Stage3):
            _draw_box(stage.trap.bounds, camera, DANGER_COLOR)
            clones = (stage.clone,) if stage.clone is not None else ()
        else:
            clones = ()
        for clone in clones:
            if clone.clone_state is not CloneState.REMOVED:
                color = DANGER_COLOR if clone.clone_state is CloneState.CHASE else CLONE_COLOR
                _draw_box(clone.collision_bounds, camera, color)
        _draw_box(player.collision_bounds, camera, PLAYER_COLOR)
    finally:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)


def _draw_solids(tile_map: TileMap, door_open: bool, camera: Camera) -> None:
    size = tile_map.tile_size
    left_column = max(0, math.floor(camera.x / size))
    bottom_row = max(0, math.floor(camera.y / size))
    right_column = min(tile_map.width, math.ceil((camera.x + camera.viewport_width) / size))
    top_row = min(tile_map.height, math.ceil((camera.y + camera.playfield_height) / size))
    for row in range(bottom_row, top_row):
        for column in range(left_column, right_column):
            if tile_map.is_wall_at(column, row, door_open):
                x, y = column * size, row * size
                _draw_box((x, x + size, y, y + size), camera, STRUCTURE_COLOR)


def _draw_interactions(stage: Stage1 | Stage2, camera: Camera) -> None:
    if not stage.has_key:
        _draw_box(stage.tile_map.key_bounds, camera, INTERACTION_COLOR)
    if stage.tile_map.exit_animation_finished:
        _draw_box(stage.tile_map.exit_bounds, camera, INTERACTION_COLOR)
    if isinstance(stage, MaintenanceSector):
        for _, switch in stage.controls.values():
            _draw_box(switch.bounds, camera, INTERACTION_COLOR)
    elif isinstance(stage, (Stage2, Stage3)):
        _draw_box(stage.switch_bounds, camera, INTERACTION_COLOR)
    elif isinstance(stage, Stage4):
        for bounds in stage.switch_bounds:
            _draw_box(bounds, camera, INTERACTION_COLOR)


def _draw_box(bounds: AABB, camera: Camera, color: Color) -> None:
    left, right, bottom, top = bounds
    x1, y1 = camera.world_to_screen(left, bottom)
    x2, y2 = camera.world_to_screen(right, top)
    pico2d.draw_rectangle(x1, y1, x2, y2, *color)
