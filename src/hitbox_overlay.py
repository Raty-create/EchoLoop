"""Draw the live collision and interaction bounds above the playfield."""

from __future__ import annotations

import math

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from entities.player import Player
from stages.motion_stage import MotionStage
from stages.tile_map import TileMap
from systems.collision import AABB

Color = tuple[int, int, int, int]

STRUCTURE_COLOR = (255, 190, 105, 152)
INTERACTION_COLOR = (148, 240, 146, 235)
PLAYER_COLOR = (106, 255, 236, 255)
DANGER_COLOR = (255, 107, 117, 255)


def draw_hitboxes(stage: MotionStage, player: Player, camera: Camera, *,
                  player_view: Camera | None = None, include_floor: bool = True) -> None:
    """Show the stage's current solid tiles, trigger ranges, and actor hitboxes."""
    sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_BLEND)
    try:
        if include_floor:
            _draw_solids(stage.tile_map, camera)
            for bounds in stage.tile_map.exit_solid_bounds:
                _draw_box(bounds, camera, STRUCTURE_COLOR)
            _draw_interactions(stage, camera)
            for control in stage.controls:
                _draw_box(control.bounds, camera, STRUCTURE_COLOR)
            if stage.flood is not None and stage.flood.floor == stage.floor:
                for deck in stage.flood.decks:
                    _draw_box(deck, camera, INTERACTION_COLOR)
            for passage in stage.blocked_passages():
                color = DANGER_COLOR if passage.kind == "float" else STRUCTURE_COLOR
                _draw_box(passage.bounds, camera, color)
            for passage in stage.passages:
                if passage.echo_plate is not None:
                    _draw_box(passage.echo_plate, camera, INTERACTION_COLOR)
            if stage.echo.clone is not None and stage.echo.floor == stage.floor:
                _draw_box(stage.echo.clone.collision_bounds, camera, PLAYER_COLOR)
            if stage.shaft is not None:
                dock = stage.shaft.docks[stage.floor]
                bounds = stage.tile_map.bounds_for_tile(dock.tile)
                if stage.intersects_solid(bounds):
                    _draw_box(bounds, camera, STRUCTURE_COLOR)
        _draw_box(player.collision_bounds, player_view or camera, PLAYER_COLOR)
    finally:
        sdl.SDL_SetRenderDrawBlendMode(sdl.renderer, sdl.SDL_BLENDMODE_NONE)


def _draw_solids(tile_map: TileMap, camera: Camera) -> None:
    size = tile_map.tile_size
    left_column = max(0, math.floor(camera.x / size))
    bottom_row = max(0, math.floor(camera.y / size))
    right_column = min(tile_map.width, math.ceil((camera.x + camera.viewport_width) / size))
    top_row = min(tile_map.height, math.ceil((camera.y + camera.playfield_height) / size))
    for row in range(bottom_row, top_row):
        for column in range(left_column, right_column):
            if tile_map.is_wall_at(column, row):
                x, y = column * size, row * size
                _draw_box((x, x + size, y, y + size), camera, STRUCTURE_COLOR)


def _draw_interactions(stage: MotionStage, camera: Camera) -> None:
    for tile, bounds in stage.tile_map.key_locations.items():
        if tile not in stage.collected_keys:
            _draw_box(bounds, camera, INTERACTION_COLOR)
    if stage.tile_map.exit_animation_finished and stage.tile_map.exit_bounds is not None:
        _draw_box(stage.tile_map.exit_bounds, camera, INTERACTION_COLOR)
    for control in stage.controls:
        _draw_box(stage.tile_map.interaction_bounds(control.tile), camera, INTERACTION_COLOR)
    for portal in stage.portals:
        if portal.floor == stage.floor:
            _draw_box(stage.tile_map.interaction_bounds(portal.tile), camera, INTERACTION_COLOR)


def _draw_box(bounds: AABB, camera: Camera, color: Color) -> None:
    left, right, bottom, top = bounds
    x1, y1 = camera.world_to_screen(left, bottom)
    x2, y2 = camera.world_to_screen(right, top)
    pico2d.draw_rectangle(x1, y1, x2, y2, *color)
