"""Two echo recordings operate separate barriers."""

from __future__ import annotations

from camera import Camera
from entities.clone import Clone, CloneState
from entities.player import Player
from entities.sliding_wall import SlidingWall
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.input_recorder import InputRecorder, LOGIC_FPS


class Stage4(Stage1):
    MAX_CLONES = 2
    WALL_TILE = "M"
    FAILURE_DISPLAY_FRAMES = int(LOGIC_FPS)

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        switches = sorted(tile_map._find_tiles(tile_map.SWITCH), key=lambda tile: tile[0])
        walls = tile_map._find_tiles(self.WALL_TILE)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != 2 or len(walls) != 1 or len(doors) != 1:
            raise ValueError("Stage 4 requires two switches, a sliding wall and a door.")
        self.switch_positions = tuple(switches)
        self.switch_bounds = tuple(tile_map.interaction_bounds(tile) for tile in switches)
        self._wall_position = tile_map.position_for_tile(walls[0])
        self._door_bounds = tile_map.bounds_for_tile(doors[0])
        self.wall = SlidingWall(*self._wall_position, tile_map.tile_size)
        self.active_switches: frozenset[tuple[int, int]] = frozenset()
        self.door_open = False
        self.recorder = InputRecorder()
        self.clones: list[Clone] = []
        self.failure_reason: str | None = None
        self._failure_frames_remaining = 0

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
            Clone(recording, *tile_map.player_start_position(),
                  tile_map.width * tile_map.tile_size, tile_map.height * tile_map.tile_size,
                  self.intersects_solid)
            for recording in recordings
        ]
        self.wall = SlidingWall(*self._wall_position, tile_map.tile_size)
        self.active_switches = frozenset()
        self.door_open = False
        self.has_key = False
        return True

    def intersects_solid(self, bounds: AABB) -> bool:
        return self.wall.blocks(bounds) or self.tile_map.intersects_solid(bounds, self.door_open)

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        if self.failure_reason is not None:
            self._failure_frames_remaining = max(0, self._failure_frames_remaining - 1)
            return
        if self.is_complete:
            return
        for clone in self.clones:
            clone.update(delta_time, player)
            if clone.clone_state is CloneState.CHASE and player.overlaps(clone.collision_bounds):
                player.set_dead()
                self.failure_reason = "각성한 분신에게 붙잡혔습니다"
                self._failure_frames_remaining = self.FAILURE_DISPLAY_FRAMES
                return

        actors = (player, *self.clones)
        self.active_switches = frozenset(
            tile for tile, bounds in zip(self.switch_positions, self.switch_bounds)
            if any(actor.is_interacting and actor.overlaps(bounds) for actor in actors)
        )
        wall_switch, door_switch = self.switch_positions
        self.wall.update(delta_time, wall_switch in self.active_switches, actors)
        self.door_open = door_switch in self.active_switches or (
            self.door_open and any(actor.overlaps(self._door_bounds) for actor in actors)
        )
        super().update(player, delta_time)

    def draw(self, camera: Camera | None = None) -> None:
        self.tile_map.draw(
            key_collected=self.has_key,
            exit_unlocked=self.exit_unlocked,
            door_open=self.door_open,
            active_switches=self.active_switches,
            camera=camera,
        )
        self.tile_map.draw_wall_panel(self.wall.x, self.wall.y, camera)
        for clone in self.clones:
            clone.draw(camera)
