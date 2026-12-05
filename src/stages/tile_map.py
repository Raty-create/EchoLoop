"""Text-based tile map loading and rendering."""

from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

import pico2d
import pico2d.pico2d as sdl

from camera import Camera
from door_art import DoorArt, door_leaf_pose
from exit_art import (
    EXIT_FRAME_HALF_WIDTH, EXIT_JAMB_BACK, EXIT_JAMB_FRONT, EXIT_LEAF_BACK,
    EXIT_LEAF_FRONT, EXIT_OPENING_HALF_WIDTH, EXIT_THRESHOLD_LIFT, ExitArt,
)
from key_art import KeyArt
from lab_art import (
    LAB_FIXTURES_PATH, LAB_LANDMARKS_PATH, LAB_OBJECTS_PATH,
    draw_lab_fixture, draw_lab_landmark, draw_lab_object,
)
from lab_depth import RAISED_LANDMARKS, LabDepthRoom, draw_mounted_equipment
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
    STAGE_TILESET_PATH = Path(__file__).parents[2] / "assets" / "stage1_tileset.png"
    STAGE2_TILESET_PATH = Path(__file__).parents[2] / "assets" / "stage2_tileset.png"
    LAB_TILESET_PATH = STAGE_TILESET_PATH.with_name("lab_depth_tiles.png")
    LAB_FLOOR_PATH = LAB_TILESET_PATH.with_name("lab_depth_floor.png")
    OBJECT_TILESET_PATH = LAB_OBJECTS_PATH
    TILESET_PATH = STAGE_TILESET_PATH
    TILESET_COLUMNS = 6
    TILESET_TILE_SIZE = 32
    FLOOR_TILES = (0, 1, 2)
    FLOOR_SHADOW = 3
    FLOOR_LANE_HORIZONTAL = 4
    FLOOR_LANE_VERTICAL = 5
    FLOOR_LANES = {FLOOR_LANE_HORIZONTAL: "horizontal", FLOOR_LANE_VERTICAL: "vertical"}
    WALL_TOP = 4
    WALL_TOP_FRONT = 5
    WALL_RISE = 0.38
    DOOR_CLOSED_HORIZONTAL = 0
    DOOR_OPEN_HORIZONTAL = 1
    DOOR_CLOSED_VERTICAL = 2
    DOOR_OPEN_VERTICAL = 3
    KEY_FRAMES = (4, 5, 6)
    SWITCH_OFF = 7
    SWITCH_ON = 8
    EXIT_OFF = 9
    EXIT_ON = 10
    KEY_ANIMATION_INTERVAL = 0.2
    EXIT_OPEN_SECONDS = 0.28
    PLAYER_SPAWN_Y_OFFSET = 0.5
    INTERACTION_HALF_SIZE = 18.0

    def __init__(
        self,
        rows: list[str],
        tile_size: int,
        stage_tileset_path: Path | None = None,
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
        self.stage_tileset_path = stage_tileset_path or self.STAGE_TILESET_PATH
        self.environment_tint = (255, 255, 255)
        self.wall_landmarks: tuple[tuple[int, int, int], ...] = ()
        self.zone_style: int | None = None
        self._zone_art: ZoneArt | None = None
        self._environment_elapsed = 0.0
        self._exit_elapsed = 0.0
        self._stage_tileset: pico2d.Image | None = None
        self._lab_floor: pico2d.Image | None = None
        self._lab_floor_lanes = (
            self._floor_lanes() if self.stage_tileset_path == self.LAB_TILESET_PATH else {}
        )
        self._object_tileset: pico2d.Image | None = None
        self._door_art: DoorArt | None = None
        self._exit_art: ExitArt | None = None
        self._lab_fixtures: pico2d.Image | None = None
        self._lab_landmarks: pico2d.Image | None = None
        self._key_animation_elapsed = 0.0
        self._key_frame = 0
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
        stage_tileset_path: Path | None = None,
    ) -> TileMap:
        """Load a tile map from a UTF-8 text file."""
        rows = path.read_text(encoding="utf-8").splitlines()
        return cls(rows, tile_size, stage_tileset_path)

    def update(self, delta_time: float) -> None:
        """Advance animated map objects."""
        if delta_time < 0:
            raise ValueError("Delta time must not be negative.")
        self._environment_elapsed += delta_time
        self._key_animation_elapsed += delta_time
        while self._key_animation_elapsed >= self.KEY_ANIMATION_INTERVAL:
            self._key_animation_elapsed -= self.KEY_ANIMATION_INTERVAL
            self._key_frame = (self._key_frame + 1) % len(self.KEY_FRAMES)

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
        self,
        exit_unlocked: bool = False,
        door_open: bool = False,
        switch_active: bool = False,
        camera: Camera | None = None,
        *,
        collected_keys: frozenset[tuple[int, int]] = frozenset(),
        active_switches: frozenset[tuple[int, int]] | None = None,
        door_fraction: float | None = None,
        layer: WorldLayer | None = None,
        switch_marks: dict[tuple[int, int], SwitchMark] | None = None,
        lab_depth: LabDepthRoom | None = None,
    ) -> None:
        """Draw floor and stage objects."""
        laboratory = self.stage_tileset_path == self.LAB_TILESET_PATH
        if self._object_tileset is None:
            if not laboratory or self.zone_style is None:
                self._stage_tileset = pico2d.load_image(str(self.stage_tileset_path))
            if laboratory:
                if self.zone_style is not None:
                    self._zone_art = ZoneArt(self.zone_style, self.tile_size)
                else:
                    sdl.SDL_SetTextureColorMod(self._stage_tileset.texture, *self.environment_tint)
                    self._lab_floor = pico2d.load_image(str(self.LAB_FLOOR_PATH))
                    sdl.SDL_SetTextureColorMod(self._lab_floor.texture, *self.environment_tint)
                self._lab_fixtures = pico2d.load_image(str(LAB_FIXTURES_PATH))
                sdl.SDL_SetTextureColorMod(self._lab_fixtures.texture, 210, 240, 188)
                if self.wall_landmarks:
                    self._lab_landmarks = pico2d.load_image(str(LAB_LANDMARKS_PATH))
            self._object_tileset = pico2d.load_image(str(self.OBJECT_TILESET_PATH))

        switch_marks = switch_marks or {}
        perspective = camera if isinstance(camera, PerspectiveView) else None
        eye_x = perspective.eye_on_plane[0] if perspective else None
        first_col, last_col = 0, self.width
        first_row, last_row = 0, self.height
        size = self.tile_size
        if camera is not None:
            first_col = max(0, math.floor(camera.x / self.tile_size))
            last_col = min(self.width, math.ceil((camera.x + camera.viewport_width) / self.tile_size))
            first_row = max(0, self.height - math.ceil(
                (camera.y + camera.playfield_height) / self.tile_size
            ))
            last_row = min(self.height, self.height - math.floor(camera.y / self.tile_size))
            if laboratory:
                # Raised sprites anchored just below the viewport can still be visible.
                last_row = min(self.height, last_row + 3)
            # A swung-open leaf can remain visible east of an offscreen doorway.
            first_col = max(0, first_col - 1)

        for row in range(first_row, last_row):
            y = (self.height - row - 0.5) * self.tile_size
            for column in range(first_col, last_col):
                tile = self.rows[row][column]
                x = (column + 0.5) * self.tile_size
                screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
                lateral_depth = abs(screen_x - eye_x) if eye_x is not None else 0
                if self._zone_art is not None and tile == self.LIQUID:
                    self._zone_art.draw_liquid(
                        screen_x, screen_y, self._liquid_banks(column, row),
                        self._environment_elapsed, (column * 3 + row * 5) % 7 / 7,
                    )
                    continue
                if self._zone_art is not None and tile in (self.EQUIPMENT, self.SERVICE_PROP):
                    self._draw_tile(self.FLOOR_TILES[0], screen_x, screen_y, column, row)
                    if lab_depth is not None and lab_depth.has_workbench(column, row):
                        if layer is None:
                            self._zone_art.draw_lab_workbench(screen_x, screen_y, perspective)
                        else:
                            layer.add(y - size / 2, self._zone_art.draw_lab_workbench,
                                      screen_x, screen_y, perspective, lateral_depth=lateral_depth)
                        continue
                    args = (screen_x, screen_y, tile == self.EQUIPMENT,
                            self._environment_elapsed, (column * 3 + row * 5) % 7 / 7)
                    if lab_depth is not None and perspective is not None:
                        south_free, west_free, east_free = self.wall_edges(column, row)
                        north_free = row == 0 or self.rows[row - 1][column] != self.WALL
                        beside_wall = not all((north_free, south_free, west_free, east_free))
                        offset = size * 0.075
                        args = (screen_x + offset * (east_free - west_free),
                                screen_y + offset * (north_free - south_free), *args[2:])
                        if layer is None:
                            self._zone_art.draw_lab_prop(*args, perspective, beside_wall)
                        else:
                            layer.add(y - size / 2, self._zone_art.draw_lab_prop, *args,
                                      perspective, beside_wall, lateral_depth=lateral_depth)
                        continue
                    if layer is None:
                        self._zone_art.draw_prop(*args)
                    else:
                        layer.add(y - size * 0.45, self._zone_art.draw_prop, *args)
                    continue
                if laboratory and tile == self.WALL:
                    self._draw_tile(self.FLOOR_TILES[0], screen_x, screen_y, column, row)
                    edges = self.wall_edges(column, row)
                    if lab_depth is not None and self._zone_art is not None:
                        opacity = lab_depth.opacity_at(column, row, perspective is not None)
                        if opacity is not None:
                            args = (screen_x, screen_y, column, row, edges, opacity, perspective)
                            if layer is None:
                                self._zone_art.draw_lab_partition(*args)
                            else:
                                layer.add(y - size / 2, self._zone_art.draw_lab_partition, *args,
                                          lateral_depth=lateral_depth)
                            continue
                    fixture = ((column * 19349663) ^ (row * 73856093)) % 29
                    self._queue_wall(edges, fixture, screen_x, screen_y, column, row, y, layer)
                    continue
                if tile == self.DOOR:
                    self._draw_tile(self._floor_tile_index(column, row), screen_x, screen_y, column, row)
                    continue
                if tile == self.EXIT and self._zone_art is not None:
                    self._draw_tile(self.FLOOR_TILES[0], screen_x, screen_y, column, row)
                    if self._exit_art is None:
                        self._exit_art = ExitArt(self.zone_style, size)
                    rise = size * EXIT_THRESHOLD_LIFT / 40
                    elapsed = self._exit_elapsed if exit_unlocked else 0.0
                    fraction = min(1.0, elapsed / self.EXIT_OPEN_SECONDS)
                    args = (screen_x, screen_y + rise, fraction, elapsed)
                    draw = self._exit_art.draw
                    if lab_depth is not None and perspective is not None:
                        draw = self._exit_art.draw_raised
                        args = (*args, perspective)
                    if layer is None:
                        draw(*args)
                    else:
                        layer.add(y + rise, draw, *args)
                    continue
                key_collected = (column, row) in collected_keys
                if tile == self.KEY:
                    self._draw_tile(self._floor_tile_index(column, row), screen_x, screen_y, column, row)
                    if not key_collected:
                        if self._key_art is None:
                            self._key_art = KeyArt(size)
                        args = (screen_x, screen_y, self._environment_elapsed,
                                (column * 3 + row * 5) % 7 / 7, perspective)
                        if layer is None:
                            self._key_art.draw(*args)
                        else:
                            layer.add(y, self._key_art.draw, *args, lateral_depth=lateral_depth)
                    continue
                tile_index = self._tile_index(
                    column,
                    row,
                    tile,
                    key_collected,
                    exit_unlocked,
                    door_open,
                    switch_active if active_switches is None else (column, row) in active_switches,
                )
                uses_object_tile = self._uses_object_tile(
                    tile, door_open, key_collected
                )
                if uses_object_tile:
                    self._draw_tile(
                        self._floor_tile_index(column, row),
                        screen_x,
                        screen_y,
                        column,
                        row,
                    )
                    self._draw_object_tile(tile_index, screen_x, screen_y)
                    mark = switch_marks.get((column, row))
                    if mark is not None:
                        draw_switch_mark(screen_x, screen_y - size * 0.36, size / 40,
                                         mark, tile_index == self.SWITCH_ON)
                else:
                    self._draw_tile(tile_index, screen_x, screen_y, column, row)

        fraction = float(door_open) if door_fraction is None else door_fraction
        for tile in self._door_positions:
            self.draw_gate(tile, fraction, camera, layer, switch_mark=switch_marks.get(tile))

        if self._lab_landmarks is not None:
            for column, row, index in self.wall_landmarks:
                if not (first_col - 1 <= column <= last_col and first_row <= row < last_row):
                    continue
                if not (0 <= column < self.width and self.rows[row][column] == self.WALL):
                    continue
                x, y = self.position_for_tile((column, row))
                screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
                args = (self._lab_landmarks, index, screen_x, screen_y, size)
                draw = draw_lab_landmark
                if lab_depth is not None and perspective is not None and index in RAISED_LANDMARKS:
                    draw = draw_mounted_equipment
                    args = (index, screen_x, screen_y, size / 40, perspective)
                if layer is None:
                    draw(*args)
                else:
                    lateral_depth = abs(screen_x - eye_x) if eye_x is not None else 0
                    layer.add(y - size / 2, draw, *args, lateral_depth=lateral_depth)

    def draw_gate(
        self, tile: tuple[int, int], open_fraction: float,
        camera: Camera | None = None, layer: WorldLayer | None = None,
        *, switch_mark: SwitchMark | None = None,
    ) -> None:
        """Draw moving doors and walls in their original doorway."""
        if self._door_art is None:
            self._door_art = DoorArt(self.tile_size)
        x, y = self.position_for_tile(tile)
        horizontal = self._door_is_horizontal(*tile)
        if layer is not None:
            scale = self.tile_size / 40
            hx, hy, dx, dy = door_leaf_pose(x, y, scale, horizontal, open_fraction)
            for position in (0.125, 0.375, 0.625, 0.875):
                bounds = centered_bounds(hx + dx * position, hy + dy * position, 5 * scale, 5 * scale)
                layer.gate_occluders.append(Occluder(bounds, DoorArt.LEAF_HEIGHT * scale))
        screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
        self._door_art.draw(
            screen_x, screen_y, y, horizontal=horizontal,
            open_fraction=open_fraction, layer=layer, switch_mark=switch_mark,
            view=camera if isinstance(camera, PerspectiveView) else None,
        )

    def draw_sliding_wall(
        self, tile: tuple[int, int], wall: SlidingWall, camera: Camera | None,
        layer: WorldLayer | None, *, switch_mark: SwitchMark | None = None,
    ) -> None:
        if not isinstance(camera, PerspectiveView) or self._zone_art is None:
            self.draw_gate(tile, wall.open_fraction, camera, layer, switch_mark=switch_mark)
            return

        foreground = layer if layer is not None else WorldLayer()
        column, row = tile
        _, gate_y = self.position_for_tile(tile)
        screen_x, gate_screen_y = camera.world_to_screen(wall.x, gate_y)
        foreground.add(gate_y - self.tile_size / 2, self._zone_art.draw_slide_track,
                       screen_x, gate_screen_y, camera, switch_mark, wall.is_open)

        left, right, bottom, top = wall.bounds
        if row > 0 and self.rows[row - 1][column] == self.WALL:
            # The static wall already renders and casts the shadow for the pocket.
            top = min(top, gate_y + self.tile_size / 2)
        if top > bottom:
            _, bottom_y = camera.world_to_screen(wall.x, bottom)
            foreground.add(bottom, self._zone_art.draw_sliding_panel, screen_x, bottom_y,
                           top - bottom, camera,
                           lateral_depth=abs(screen_x - camera.eye_on_plane[0]))
            foreground.gate_occluders.append(Occluder(
                (left, right, bottom, top), ZoneArt.SLIDING_PANEL_HEIGHT * self.tile_size / 40,
            ))
        if layer is None:
            foreground.draw()

    def _queue_wall(
        self, edges: tuple[bool, bool, bool], fixture: int, x: float, y: float, column: int, row: int,
        world_y: float, layer: WorldLayer | None,
    ) -> None:
        if layer is None:
            self._draw_wall(edges, fixture, x, y, column, row)
        else:
            layer.add(world_y - self.tile_size / 2, self._draw_wall, edges, fixture, x, y, column, row)

    def wall_edges(self, column: int, row: int) -> tuple[bool, bool, bool]:
        """Return the exposed south, west and east edges of a wall tile."""
        return (
            row + 1 == self.height or self.rows[row + 1][column] != self.WALL,
            column == 0 or self.rows[row][column - 1] != self.WALL,
            column + 1 == self.width or self.rows[row][column + 1] != self.WALL,
        )

    def _draw_wall(
        self, edges: tuple[bool, bool, bool], fixture: int, x: float, y: float, column: int, row: int,
    ) -> None:
        size = self.tile_size
        rise = round(size * self.WALL_RISE)
        if self._zone_art is not None:
            self._zone_art.draw_wall(x, y, column, row, rise, edges)
        else:
            if edges[0]:
                self._draw_lab_tile(self._stage_tileset, self.WALL_TOP_FRONT, x, y - (size - rise) / 2, rise)
            self._draw_lab_tile(self._stage_tileset, self.WALL_TOP, x, y + rise, size)
        if fixture < 3:
            draw_lab_fixture(self._lab_fixtures, fixture, x, y + rise, size)

    def _uses_object_tile(
        self, tile: str, door_open: bool, key_collected: bool = False
    ) -> bool:
        return (
            tile in (*self.SWITCH_TILES, self.EXIT)
            or tile == self.KEY
            and not key_collected
        )

    def _draw_tile(self, tile_index: int, x: float, y: float, column: int, row: int) -> None:
        if self.stage_tileset_path == self.LAB_TILESET_PATH:
            if self._zone_art is None:
                self._draw_lab_tile(self._lab_floor, tile_index, x, y, self.tile_size)
            else:
                self._zone_art.draw_floor(x, y, column, row, self.FLOOR_LANES.get(tile_index))
            return
        self._stage_tileset.clip_draw(
            tile_index * self.TILESET_TILE_SIZE,
            0,
            self.TILESET_TILE_SIZE,
            self.TILESET_TILE_SIZE,
            x,
            y,
            self.tile_size,
            self.tile_size,
        )

    def _draw_lab_tile(
        self, atlas: pico2d.Image, tile_index: int, x: float, y: float, height: int
    ) -> None:
        cell_width = atlas.w // 3
        cell_height = atlas.h // 2
        row, column = divmod(tile_index, 3)
        # Trim the narrow dividers in the source atlas.
        inset = 3
        atlas.clip_draw(
            column * cell_width + inset, (1 - row) * cell_height + inset,
            cell_width - 2 * inset, cell_height - 2 * inset, x, y, self.tile_size, height,
        )

    def _draw_object_tile(self, tile_index: int, x: float, y: float) -> None:
        draw_lab_object(self._object_tileset, tile_index, x, y, self.tile_size)

    def _liquid_banks(self, column: int, row: int) -> tuple[bool, bool, bool, bool]:
        return (
            row == 0 or self.rows[row - 1][column] != self.LIQUID,
            column == self.width - 1 or self.rows[row][column + 1] != self.LIQUID,
            row == self.height - 1 or self.rows[row + 1][column] != self.LIQUID,
            column == 0 or self.rows[row][column - 1] != self.LIQUID,
        )

    def _tile_index(
        self,
        column: int,
        row: int,
        tile: str,
        key_collected: bool,
        exit_unlocked: bool,
        door_open: bool,
        switch_active: bool,
    ) -> int:
        """Select a tileset cell from tile type, state, and neighbors."""
        if tile == self.FLOOR:
            return self._floor_tile_index(column, row)
        if tile == self.WALL:
            return self._wall_tile_index(column, row)
        if tile == self.DOOR:
            if self._door_is_horizontal(column, row):
                return (
                    self.DOOR_OPEN_HORIZONTAL
                    if door_open
                    else self.DOOR_CLOSED_HORIZONTAL
                )
            return (
                self.DOOR_OPEN_VERTICAL
                if door_open
                else self.DOOR_CLOSED_VERTICAL
            )
        if tile == self.KEY:
            return (
                self._floor_tile_index(column, row)
                if key_collected
                else self.KEY_FRAMES[self._key_frame]
            )
        if tile in self.SWITCH_TILES:
            return self.SWITCH_ON if switch_active else self.SWITCH_OFF
        if tile == self.EXIT:
            return self.EXIT_ON if exit_unlocked else self.EXIT_OFF
        return self._floor_tile_index(column, row)

    def _is_wall_tile(self, column: int, row: int) -> bool:
        """Return whether a tile is wall-like for stable neighbor rendering.

        Doors count as walls here even while open so adjacent wall and floor
        shadow tiles keep the same image instead of changing with door state.
        """
        if not 0 <= column < self.width or not 0 <= row < self.height:
            return True
        tile = self.rows[row][column]
        return tile == self.WALL or tile == self.DOOR

    def _floor_tile_index(self, column: int, row: int) -> int:
        """Select a floor tile, shadowed where a wall is directly above."""
        lane = self._lab_floor_lanes.get((column, row))
        if lane is not None:
            return lane
        if self._is_wall_tile(column, row - 1):
            return self.FLOOR_SHADOW
        if self.stage_tileset_path == self.LAB_TILESET_PATH:
            # Scatter scuffs and vents without a repeating diagonal stripe.
            variation = ((column * 73856093) ^ (row * 19349663)) % 23
            return 2 if variation == 0 else int(variation < 6)
        return self.FLOOR_TILES[(column + row) % len(self.FLOOR_TILES)]

    def _floor_lanes(self) -> dict[tuple[int, int], int]:
        lanes = {}
        gates = self._find_tiles(self.DOOR) + self._find_tiles(self.SLIDING_WALL)
        for column, row in gates:
            vertical = self._door_is_horizontal(column, row)
            tile = self.FLOOR_LANE_VERTICAL if vertical else self.FLOOR_LANE_HORIZONTAL
            lanes[column, row] = tile
            for direction in (-1, 1):
                for distance in (1, 2):
                    x = column if vertical else column + direction * distance
                    y = row + direction * distance if vertical else row
                    if not (0 <= x < self.width and 0 <= y < self.height):
                        break
                    if self.rows[y][x] not in (self.FLOOR, self.PLAYER_START):
                        break
                    lanes[x, y] = tile
        return lanes

    def _wall_tile_index(self, column: int, row: int) -> int:
        """Select a wall surface for the low top-down view.

        Every wall shows its raised top face. Only the southern edge of a
        wall, where floor is directly below it, also shows the darker front
        face. Thick wall blocks therefore stay solid instead of gaining a
        dark stripe wherever floor happens to be above them.
        """
        if self._is_wall_tile(column, row + 1):
            return self.WALL_TOP
        return self.WALL_TOP_FRONT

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
