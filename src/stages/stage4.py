"""Echo recordings operate linked switches and barriers."""

from __future__ import annotations

from camera import Camera
from entities.clone import Clone, CloneState
from entities.door_motion import DoorMotion
from entities.player import Player
from entities.sliding_wall import SlidingWall
from entities.toggle_switch import ToggleSwitch
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from switch_art import SwitchMark
from systems.collision import AABB
from systems.input_recorder import InputRecorder, LOGIC_FPS
from world_layer import WorldLayer


class Stage4(Stage1):
    MAX_CLONES = 2
    WALL_TILE = TileMap.SLIDING_WALL
    FAILURE_DISPLAY_FRAMES = int(LOGIC_FPS)
    LATCH_BARRIERS_WITH_KEY = False

    def __init__(
        self, tile_map: TileMap, *, alternate_switches: tuple[tuple[int, int], ...] = (),
    ) -> None:
        super().__init__(tile_map)
        pressure_tiles = tile_map._find_tiles(tile_map.SWITCH)
        toggles = tile_map._find_tiles(tile_map.TOGGLE_SWITCH)
        switches = sorted((*pressure_tiles, *toggles, *alternate_switches),
                          key=lambda tile: tile[0])
        walls = sorted(tile_map._find_tiles(self.WALL_TILE), key=lambda tile: tile[0])
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != self.MAX_CLONES or len(walls) != len(switches) - 1 or len(doors) != 1:
            raise ValueError("Each switch must control one barrier, with the last controlling the door.")
        self.switch_positions = tuple(switches)
        self.switch_bounds = tuple(tile_map.interaction_bounds(tile) for tile in switches)
        self._pressure_plate_bounds = {tile: tile_map.interaction_bounds(tile) for tile in pressure_tiles}
        self._awakening_barriers_latched: set[int] = set()
        self.toggle_switches = {
            tile: ToggleSwitch(tile_map.interaction_bounds(tile)) for tile in toggles
        }
        self._wall_tiles = tuple(walls)
        self._switch_marks = {}
        if toggles:
            for switch, gate in zip(switches, (*walls, doors[0])):
                mark = SwitchMark.TOGGLE if switch in self.toggle_switches else SwitchMark.PRESSURE
                self._switch_marks[switch] = self._switch_marks[gate] = mark
        self._door_motion = DoorMotion(tile_map.bounds_for_tile(doors[0]))
        self.walls = self._closed_walls()
        self.active_switches: frozenset[tuple[int, int]] = frozenset()
        self.door_open = False
        self.recorder = InputRecorder()
        self.clones: list[Clone] = []
        self._chase_hazards: tuple[AABB, ...] = ()
        self.failure_reason: str | None = None
        self._failure_frames_remaining = 0

    @property
    def wall(self) -> SlidingWall:
        return self.walls[0]

    def _closed_walls(self) -> tuple[SlidingWall, ...]:
        return tuple(
            SlidingWall(*self.tile_map.position_for_tile(tile), self.tile_map.tile_size)
            for tile in self._wall_tiles
        )

    @property
    def can_record(self) -> bool:
        return len(self.clones) < self.MAX_CLONES and self.failure_reason is None

    @property
    def restart_ready(self) -> bool:
        return self.failure_reason is not None and self._failure_frames_remaining == 0

    def record_frame(self, pressed_keys: frozenset[int], interacting: bool, moved: bool) -> None:
        if self.can_record:
            self.recorder.record_frame(pressed_keys, interacting, moved)

    def finish_recording(self, player: Player) -> bool:
        if not self.can_record or not self.recorder.frame_count:
            return False
        recordings = [clone.recording for clone in self.clones]
        recordings.append(self.recorder.finish(end_interacting=player.is_interacting))
        tile_map = self.tile_map
        self.clones = [
            Clone(recording, *self.recording_start,
                  tile_map.width * tile_map.tile_size, tile_map.height * tile_map.tile_size,
                  self.intersects_solid, tile_size=tile_map.tile_size, chase_hazards=self._chase_hazards)
            for recording in recordings
        ]
        self.walls = self._closed_walls()
        self.active_switches = frozenset()
        self._awakening_barriers_latched.clear()
        for switch in self.toggle_switches.values():
            switch.reset()
        self.door_open = False
        self._door_motion.reset()
        self._reset_keys()
        self.tile_map.update_exit(False)
        return True

    def intersects_solid(self, bounds: AABB) -> bool:
        return any(wall.blocks(bounds) for wall in self.walls) or self.tile_map.intersects_solid(
            bounds, self.door_open
        )

    def _vision_barriers(self) -> tuple[AABB, ...]:
        return tuple(wall.bounds for wall in self.walls if not wall.is_open)

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        if self.failure_reason is not None:
            self._failure_frames_remaining = max(0, self._failure_frames_remaining - 1)
            return
        if self.is_complete:
            return
        awakening_plates = set()
        for clone in tuple(self.clones):
            if self._update_clone(clone, player, delta_time):
                awakening_plates.update(tile for tile, bounds in self._pressure_plate_bounds.items()
                                        if clone.overlaps(bounds))
            if clone.clone_state is CloneState.REMOVED:
                self.clones.remove(clone)
            elif clone.clone_state is CloneState.CHASE and player.overlaps(clone.collision_bounds):
                self._fail(player, "각성한 분신에게 붙잡혔습니다")
                return

        actors = (player, *self.clones)
        self.active_switches = self._update_switches(actors)
        if awakening_plates:
            held = self.active_switches | awakening_plates
            for index in range(len(self.walls) + 1):
                if awakening_plates.intersection(self._barrier_switches(index)) and self._barrier_power(index, held):
                    self._awakening_barriers_latched.add(index)
        latched = self.LATCH_BARRIERS_WITH_KEY and self.has_key
        requested = [latched or index in self._awakening_barriers_latched
                     or self._barrier_power(index, self.active_switches) for index in range(len(self.walls) + 1)]
        for wall, active in zip(self.walls, requested):
            wall.update(delta_time, active, actors)
        self.door_open = self._door_motion.update(
            delta_time, requested[-1], self.door_open, actors,
        )
        super().update(player, delta_time)

    def _update_switches(self, actors: tuple[Player, ...]) -> frozenset[tuple[int, int]]:
        active_switches = set()
        for tile, bounds in zip(self.switch_positions, self.switch_bounds):
            toggle = self.toggle_switches.get(tile)
            if toggle is not None:
                active = toggle.update(actors)
            else:
                active = any(actor.is_interacting and actor.overlaps(bounds) for actor in actors)
            if active:
                active_switches.add(tile)
        return frozenset(active_switches)

    def _barrier_switches(self, index: int) -> tuple[tuple[int, int], ...]:
        return (self.switch_positions[index],)

    def _barrier_power(self, index: int, active: frozenset[tuple[int, int]]) -> bool:
        return all(tile in active for tile in self._barrier_switches(index))

    def _update_clone(self, clone: Clone, player: Player, delta_time: float) -> bool:
        return clone.update(delta_time, player)

    def _fail(self, player: Player, reason: str) -> None:
        player.set_dead()
        self.failure_reason = reason
        self._failure_frames_remaining = self.FAILURE_DISPLAY_FRAMES

    def _draw_map(self, camera: Camera | None, layer: WorldLayer | None) -> None:
        self._draw_tiles(
            camera, layer,
            door_open=self.door_open,
            door_fraction=self._door_motion.open_fraction,
            active_switches=self.active_switches,
            switch_marks=self._switch_marks,
        )
        for tile, wall in zip(self._wall_tiles, self.walls):
            self.tile_map.draw_sliding_wall(tile, wall, camera, layer,
                                            switch_mark=self._switch_marks.get(tile))

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        self._draw_map(camera, layer)
        for clone in self.clones:
            self._draw_echo(clone, camera, layer)
