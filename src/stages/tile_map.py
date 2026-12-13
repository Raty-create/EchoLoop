"""Text-based tile map loading and rendering."""

from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

import pico2d

from door_art import DoorArt, door_leaf_pose
from exit_art import (
    EXIT_FRAME_HALF_WIDTH, EXIT_JAMB_BACK, EXIT_JAMB_FRONT, EXIT_LEAF_BACK,
    EXIT_LEAF_FRONT, EXIT_OPENING_HALF_WIDTH, EXIT_THRESHOLD_LIFT, ExitArt,
)
from key_art import KeyArt
from lab_art import LAB_OBJECTS_PATH, draw_lab_switch
from lab_depth import LabDepthRoom, draw_mounted_equipment
from perspective import PerspectiveView
from point_light import Occluder
from switch_art import SwitchMark, draw_switch_mark
from systems.collision import AABB, centered_bounds
from world_layer import WorldLayer
from zone_art import ZoneArt

if TYPE_CHECKING:
    from entities.sliding_wall import SlidingWall


class TileMap:
    """A rectangular map made from walls, floors, and stage objects."""

    WALL = "#"
    FLOOR = "."
    PLAYER_START = "P"
    KEY = "K"
    EXIT = "E"
    SWITCH = "S"
    DIAMOND_PLATE = "B"
    POWER_ROUTER = "V"
    RECORDING_PAD = "A"
    SEQUENCE_SWITCHES = ("X", "G", "Y", "Z")
    SWITCH_TILES = (SWITCH, DIAMOND_PLATE, POWER_ROUTER, RECORDING_PAD, *SEQUENCE_SWITCHES)
    CLUE_DESKS = ("?", "!", "%")
    JOURNAL_DESK = "J"
    DOOR = "D"
    SLIDING_WALL = "M"
    EQUIPMENT = "O"
    SERVICE_PROP = "o"
    LIQUID = "~"
    SOLID_TILES = frozenset((WALL, EQUIPMENT, SERVICE_PROP, LIQUID, *CLUE_DESKS, JOURNAL_DESK))
    EXIT_OPEN_SECONDS = 0.28
    PLAYER_SPAWN_Y_OFFSET = 0.5
    INTERACTION_HALF_SIZE = 18.0

    def __init__(
        self,
        rows: list[str],
        tile_size: int,
    ) -> None:
        if not rows or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Tile map must contain equally sized rows.")

        starts = [
            (column, row)
            for row, tiles in enumerate(rows)
            for column, tile in enumerate(tiles)
            if tile == self.PLAYER_START
        ]
        if len(starts) != 1:
            raise ValueError("Tile map must contain exactly one player start.")

        self.rows = rows
        self.tile_size = tile_size
        self.width = len(rows[0])
        self.height = len(rows)
        self.player_start = starts[0]

        keys = self._find_tiles(self.KEY)
        exits = self._find_tiles(self.EXIT)
        if not keys or len(exits) != 1:
            raise ValueError("Tile map must contain at least one key and exactly one exit.")

        self.key_position = keys[0]
        self.key_locations = {tile: self.interaction_bounds(tile) for tile in keys}
        self.exit_position = exits[0]
        self._door_positions = tuple(self._find_tiles(self.DOOR))
        self.key_bounds = self.key_locations[self.key_position]
        x, y = self.position_for_tile(self.exit_position)
        scale = tile_size / 40
        threshold = y + EXIT_THRESHOLD_LIFT * scale
        outer, inner = EXIT_FRAME_HALF_WIDTH * scale, EXIT_OPENING_HALF_WIDTH * scale
        front, back = threshold + EXIT_JAMB_FRONT * scale, threshold + EXIT_JAMB_BACK * scale
        self._exit_jambs = ((x - outer, x - inner, front, back),
                            (x + inner, x + outer, front, back))
        self.exit_bounds = (x - inner, x + inner, threshold + EXIT_LEAF_FRONT * scale,
                            threshold + EXIT_LEAF_BACK * scale)
        self.wall_landmarks: tuple[tuple[int, int, int], ...] = ()
        self.zone_style = 0
        self._zone_art: ZoneArt | None = None
        self._environment_elapsed = 0.0
        self._exit_elapsed = 0.0
        self._lab_floor_lanes = self._floor_lanes()
        self._object_tileset: pico2d.Image | None = None
        self._door_art: DoorArt | None = None
        self._exit_art: ExitArt | None = None
        self._key_art: KeyArt | None = None

    def _find_tiles(self, tile_type: str) -> list[tuple[int, int]]:
        return [
            (column, row)
            for row, tiles in enumerate(self.rows)
            for column, tile in enumerate(tiles)
            if tile == tile_type
        ]

    @classmethod
    def from_file(
        cls,
        path: Path,
        tile_size: int,
    ) -> TileMap:
        """Load a tile map from a UTF-8 text file."""
        rows = path.read_text(encoding="utf-8").splitlines()
        return cls(rows, tile_size)

    def update(self, delta_time: float) -> None:
        """Advance animated map objects."""
        if delta_time < 0:
            raise ValueError("Delta time must not be negative.")
        self._environment_elapsed += delta_time

    def update_exit(self, unlocked: bool, delta_time: float = 0.0) -> None:
        """Advance the exit effect while unlocked or reset it to its closed pose."""
        self._exit_elapsed = self._exit_elapsed + delta_time if unlocked else 0.0

    @property
    def exit_animation_finished(self) -> bool:
        return self._exit_elapsed >= self.EXIT_OPEN_SECONDS

    @property
    def exit_elapsed(self) -> float:
        return self._exit_elapsed

    @property
    def exit_jambs(self) -> tuple[AABB, AABB]:
        return self._exit_jambs

    @property
    def exit_solid_bounds(self) -> tuple[AABB, ...]:
        """The jambs always block movement. The leaves clear when fully open."""
        return self._exit_jambs if self.exit_animation_finished else (*self._exit_jambs, self.exit_bounds)

    def can_exit(self, bounds: AABB) -> bool:
        """Require the actor's whole footprint width to fit inside the doorway."""
        left, right, bottom, top = bounds
        lo, hi, front, back = self.exit_bounds
        return self.exit_animation_finished and lo <= left < right <= hi and top > front and bottom < back

    @property
    def environment_elapsed(self) -> float:
        return self._environment_elapsed

    def player_start_position(self) -> tuple[float, float]:
        """Return the player start in the game's bottom-left coordinate system."""
        column, row = self.player_start
        return (
            (column + 0.5) * self.tile_size,
            (self.height - row - 0.5 + self.PLAYER_SPAWN_Y_OFFSET)
            * self.tile_size,
        )

    def is_wall_at(self, column: int, row: int, door_open: bool = False) -> bool:
        """Return whether a tile coordinate contains a wall."""
        if not 0 <= column < self.width or not 0 <= row < self.height:
            return True
        tile = self.rows[self.height - row - 1][column]
        return tile in self.SOLID_TILES or (tile == self.DOOR and not door_open)

    def is_solid_at(self, x: float, y: float, door_open: bool = False) -> bool:
        """Return whether a world position is inside a wall tile."""
        column = int(x // self.tile_size)
        row = int(y // self.tile_size)
        return self.is_wall_at(column, row, door_open) or any(
            left <= x < right and bottom <= y < top
            for left, right, bottom, top in self.exit_solid_bounds
        )

    def intersects_solid(self, bounds: AABB, door_open: bool = False) -> bool:
        """Check each tile the box enters, allowing contact along a tile edge."""
        left, right, bottom, top = bounds
        if left >= right or bottom >= top:
            return False
        size = self.tile_size
        columns = range(math.floor(left / size), math.ceil(right / size))
        rows = range(math.floor(bottom / size), math.ceil(top / size))
        return any(
            self.is_wall_at(column, row, door_open)
            for row in rows for column in columns
        ) or any(
            left < hi and right > lo and bottom < ceiling and top > floor
            for lo, hi, floor, ceiling in self.exit_solid_bounds
        )

    def position_for_tile(self, tile: tuple[int, int]) -> tuple[float, float]:
        """Return the world-space center of a map tile."""
        column, row = tile
        return (
            (column + 0.5) * self.tile_size,
            (self.height - row - 0.5) * self.tile_size,
        )

    def bounds_for_tile(self, tile: tuple[int, int]) -> AABB:
        """Return the tile's world-space left, right, bottom, and top edges."""
        x, y = self.position_for_tile(tile)
        half_size = self.tile_size / 2
        return centered_bounds(x, y, half_size, half_size)

    def interaction_bounds(self, tile: tuple[int, int]) -> AABB:
        """Return the AABB used to activate an objective or switch."""
        x, y = self.position_for_tile(tile)
        return centered_bounds(x, y, self.INTERACTION_HALF_SIZE, self.INTERACTION_HALF_SIZE)

    def draw(
        self, camera: PerspectiveView, layer: WorldLayer, *,
        lab_depth: LabDepthRoom,
        exit_unlocked: bool = False,
        switch_active: bool = False,
        collected_keys: frozenset[tuple[int, int]] = frozenset(),
        active_switches: frozenset[tuple[int, int]] | None = None,
        door_fraction: float = 0.0,
        switch_marks: dict[tuple[int, int], SwitchMark] | None = None,
    ) -> None:
        """Draw floor tiles and queue projected objects in depth order."""
        if self._zone_art is None:
            self._zone_art = ZoneArt(self.zone_style, self.tile_size)
            self._object_tileset = pico2d.load_image(str(LAB_OBJECTS_PATH))
        art = self._zone_art
        switch_marks = switch_marks or {}
        eye_x = camera.eye_on_plane[0]
        size = self.tile_size
        # Leaves can swing east and raised objects can extend above the viewport.
        first_col = max(0, math.floor(camera.x / size) - 1)
        last_col = min(self.width, math.ceil((camera.x + camera.viewport_width) / size))
        first_row = max(0, self.height - math.ceil((camera.y + camera.playfield_height) / size))
        last_row = min(self.height, self.height - math.floor(camera.y / size) + 3)

        for row in range(first_row, last_row):
            y = (self.height - row - 0.5) * size
            for column in range(first_col, last_col):
                tile = self.rows[row][column]
                position = column, row
                x = (column + 0.5) * size
                screen_x, screen_y = camera.world_to_screen(x, y)
                lateral_depth = abs(screen_x - eye_x)
                phase = (column * 3 + row * 5) % 7 / 7
                if tile == self.LIQUID:
                    art.draw_liquid(screen_x, screen_y, self._liquid_banks(column, row),
                                    self._environment_elapsed, phase)
                    continue

                art.draw_floor(screen_x, screen_y, column, row, self._lab_floor_lanes.get(position))

                if tile in (self.EQUIPMENT, self.SERVICE_PROP):
                    if lab_depth.has_workbench(column, row):
                        layer.add(y - size / 2, art.draw_lab_workbench, screen_x, screen_y, camera,
                                  lateral_depth=lateral_depth)
                    else:
                        south_free, west_free, east_free = self.wall_edges(column, row)
                        north_free = row == 0 or self.rows[row - 1][column] != self.WALL
                        beside_wall = not all((north_free, south_free, west_free, east_free))
                        offset = size * 0.075
                        layer.add(y - size / 2, art.draw_lab_prop,
                                  screen_x + offset * (east_free - west_free),
                                  screen_y + offset * (north_free - south_free),
                                  tile == self.EQUIPMENT, self._environment_elapsed, phase,
                                  camera, beside_wall, lateral_depth=lateral_depth)
                elif tile == self.WALL:
                    layer.add(y - size / 2, art.draw_lab_partition, screen_x, screen_y, column, row,
                              self.wall_edges(column, row), lab_depth.opacity_at(column, row), camera,
                              lateral_depth=lateral_depth)
                elif tile == self.EXIT:
                    if self._exit_art is None:
                        self._exit_art = ExitArt(self.zone_style, size)
                    rise = size * EXIT_THRESHOLD_LIFT / 40
                    elapsed = self._exit_elapsed if exit_unlocked else 0.0
                    fraction = min(1.0, elapsed / self.EXIT_OPEN_SECONDS)
                    layer.add(y + rise, self._exit_art.draw, screen_x, screen_y + rise,
                              fraction, elapsed, camera)
                elif tile == self.KEY and position not in collected_keys:
                    if self._key_art is None:
                        self._key_art = KeyArt(size)
                    layer.add(y, self._key_art.draw, screen_x, screen_y,
                              self._environment_elapsed, phase, camera, lateral_depth=lateral_depth)
                elif tile in self.SWITCH_TILES:
                    active = switch_active if active_switches is None else position in active_switches
                    draw_lab_switch(self._object_tileset, screen_x, screen_y, size, active)
                    mark = switch_marks.get(position)
                    if mark is not None:
                        draw_switch_mark(screen_x, screen_y - size * 0.36, size / 40, mark, active)

        for tile in self._door_positions:
            self.draw_gate(tile, door_fraction, camera, layer, switch_mark=switch_marks.get(tile))

        for column, row, index in self.wall_landmarks:
            if not (first_col - 1 <= column <= last_col and first_row <= row < last_row):
                continue
            if not (0 <= column < self.width and self.rows[row][column] == self.WALL):
                continue
            x, y = self.position_for_tile((column, row))
            screen_x, screen_y = camera.world_to_screen(x, y)
            layer.add(y - size / 2, draw_mounted_equipment, index, screen_x, screen_y,
                      size / 40, camera, lateral_depth=abs(screen_x - eye_x))

    def draw_gate(
        self, tile: tuple[int, int], open_fraction: float,
        camera: PerspectiveView, layer: WorldLayer,
        *, switch_mark: SwitchMark | None = None,
    ) -> None:
        """Draw moving doors and walls in their original doorway."""
        if self._door_art is None:
            self._door_art = DoorArt(self.tile_size)
        x, y = self.position_for_tile(tile)
        horizontal = self._door_is_horizontal(*tile)
        scale = self.tile_size / 40
        hx, hy, dx, dy = door_leaf_pose(x, y, scale, horizontal, open_fraction)
        for position in (0.125, 0.375, 0.625, 0.875):
            bounds = centered_bounds(hx + dx * position, hy + dy * position, 5 * scale, 5 * scale)
            layer.gate_occluders.append(Occluder(bounds, DoorArt.LEAF_HEIGHT * scale))
        screen_x, screen_y = camera.world_to_screen(x, y)
        self._door_art.draw(
            screen_x, screen_y, y, horizontal=horizontal,
            open_fraction=open_fraction, layer=layer, switch_mark=switch_mark, view=camera,
        )

    def draw_sliding_wall(
        self, tile: tuple[int, int], wall: SlidingWall, camera: PerspectiveView,
        layer: WorldLayer, *, switch_mark: SwitchMark | None = None,
    ) -> None:
        assert self._zone_art is not None
        column, row = tile
        _, gate_y = self.position_for_tile(tile)
        screen_x, gate_screen_y = camera.world_to_screen(wall.x, gate_y)
        layer.add(gate_y - self.tile_size / 2, self._zone_art.draw_slide_track,
                  screen_x, gate_screen_y, camera, switch_mark, wall.is_open)

        left, right, bottom, top = wall.bounds
        if row > 0 and self.rows[row - 1][column] == self.WALL:
            # The static wall already renders and casts the shadow for the pocket.
            top = min(top, gate_y + self.tile_size / 2)
        if top > bottom:
            _, bottom_y = camera.world_to_screen(wall.x, bottom)
            layer.add(bottom, self._zone_art.draw_sliding_panel, screen_x, bottom_y,
                      top - bottom, camera, lateral_depth=abs(screen_x - camera.eye_on_plane[0]))
            layer.gate_occluders.append(Occluder(
                (left, right, bottom, top), ZoneArt.SLIDING_PANEL_HEIGHT * self.tile_size / 40,
            ))

    def wall_edges(self, column: int, row: int) -> tuple[bool, bool, bool]:
        """Return the exposed south, west and east edges of a wall tile."""
        return (
            row + 1 == self.height or self.rows[row + 1][column] != self.WALL,
            column == 0 or self.rows[row][column - 1] != self.WALL,
            column + 1 == self.width or self.rows[row][column + 1] != self.WALL,
        )


    def _liquid_banks(self, column: int, row: int) -> tuple[bool, bool, bool, bool]:
        return (
            row == 0 or self.rows[row - 1][column] != self.LIQUID,
            column == self.width - 1 or self.rows[row][column + 1] != self.LIQUID,
            row == self.height - 1 or self.rows[row + 1][column] != self.LIQUID,
            column == 0 or self.rows[row][column - 1] != self.LIQUID,
        )


    def _is_wall_tile(self, column: int, row: int) -> bool:
        """Treat doors and map edges as walls when determining gate orientation."""
        if not 0 <= column < self.width or not 0 <= row < self.height:
            return True
        tile = self.rows[row][column]
        return tile == self.WALL or tile == self.DOOR

    def _floor_lanes(self) -> dict[tuple[int, int], str]:
        lanes = {}
        gates = self._find_tiles(self.DOOR) + self._find_tiles(self.SLIDING_WALL)
        for column, row in gates:
            vertical = self._door_is_horizontal(column, row)
            lane = "vertical" if vertical else "horizontal"
            lanes[column, row] = lane
            for direction in (-1, 1):
                for distance in (1, 2):
                    x = column if vertical else column + direction * distance
                    y = row + direction * distance if vertical else row
                    if not (0 <= x < self.width and 0 <= y < self.height):
                        break
                    if self.rows[y][x] not in (self.FLOOR, self.PLAYER_START):
                        break
                    lanes[x, y] = lane
        return lanes

    def _door_is_horizontal(self, column: int, row: int) -> bool:
        """Return whether a door is set into a horizontally running wall."""
        left = self._is_wall_tile(column - 1, row)
        right = self._is_wall_tile(column + 1, row)
        above = self._is_wall_tile(column, row - 1)
        below = self._is_wall_tile(column, row + 1)

        horizontal_walls = left or right
        vertical_walls = above or below
        if horizontal_walls == vertical_walls:
            return True
        return horizontal_walls
