"""Stage 3 introduces awakening and luring an echo into a trap."""

from __future__ import annotations

from camera import Camera
from entities.clone import Clone, CloneState
from entities.door_motion import DoorMotion
from entities.player import Player
from entities.trap import Trap
from stages.journals import JOURNALS
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.input_recorder import InputRecorder, LOGIC_FPS
from world_layer import WorldLayer


class Stage3(Stage1):
    """Use an echo to open the door, then lure it into spikes to unlock the exit."""

    JOURNAL = JOURNALS[3]
    TILESET_PATH = TileMap.STAGE_TILESET_PATH.with_name("stage3_tileset.png")
    FAILURE_DISPLAY_FRAMES = int(LOGIC_FPS)

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        traps = tile_map._find_tiles(Trap.TILE)
        switches = tile_map._find_tiles(tile_map.SWITCH)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(traps) != 1 or len(switches) != 1 or len(doors) != 1:
            raise ValueError("Stage 3 must contain exactly one trap, switch, and door.")
        self.trap = Trap(*tile_map.position_for_tile(traps[0]), tile_map.tile_size)
        self.switch_position = switches[0]
        self.switch_bounds = tile_map.interaction_bounds(self.switch_position)
        self._door_motion = DoorMotion(tile_map.bounds_for_tile(doors[0]))
        self.switch_active = False
        self.door_open = False
        self._awakening_door_latched = False
        self.echo_disarmed = False
        self.recorder = InputRecorder()
        self.clone: Clone | None = None
        self.failure_reason: str | None = None
        self._failure_frames_remaining = 0

    @property
    def restart_ready(self) -> bool:
        return self.failure_reason is not None and self._failure_frames_remaining == 0

    @property
    def can_record(self) -> bool:
        return self.clone is None and not self.echo_disarmed and self.failure_reason is None

    @property
    def exit_unlocked(self) -> bool:
        return self.has_key and self.echo_disarmed

    def record_frame(
        self,
        pressed_keys: set[int] | frozenset[int],
        interacting: bool,
        moved: bool,
    ) -> None:
        if self.can_record:
            self.recorder.record_frame(pressed_keys, interacting, moved)

    def finish_recording(self, player: Player) -> bool:
        if not self.can_record or self.recorder.frame_count == 0:
            return False
        self.clone = Clone(
            self.recorder.finish(end_interacting=player.is_interacting),
            *self.tile_map.player_start_position(),
            self.tile_map.width * self.tile_map.tile_size,
            self.tile_map.height * self.tile_map.tile_size,
            self._intersects_solid,
            tile_size=self.tile_map.tile_size,
            chase_hazards=(self.trap.bounds,),
        )
        self.switch_active = False
        self.door_open = False
        self._awakening_door_latched = False
        self._door_motion.reset()
        self._reset_keys()
        self.tile_map.update_exit(False)
        return True

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        self._update_echo_deaths(delta_time)
        if self.failure_reason is not None:
            self._failure_frames_remaining = max(0, self._failure_frames_remaining - 1)
            return
        if self.is_complete:
            return
        if self.trap.touches(player):
            self.effect_events.append(("spike_player", self.trap.x, self.trap.y))
            self._fail(player, "플레이어가 가시 함정에 닿았습니다")
            return

        clone = self.clone
        if clone is not None:
            if clone.update(delta_time, player) and clone.overlaps(self.switch_bounds):
                self._awakening_door_latched = True
            if self.trap.touches(clone):
                self.effect_events.append(("spike_echo", self.trap.x, self.trap.y))
                self.echo_disarmed = clone.clone_state is CloneState.CHASE
                self._start_echo_death(clone)
                self.clone = None
                if not self.echo_disarmed:
                    self._reset_keys()
                    player.move_to(*self.tile_map.player_start_position())
            elif clone.clone_state is CloneState.CHASE and player.overlaps(
                clone.collision_bounds
            ):
                self._fail(player, "각성한 분신에게 붙잡혔습니다")
                return

        actors = (player, self.clone) if self.clone is not None else (player,)
        self.switch_active = any(self._holds_switch(actor) for actor in actors)
        super().update(player, delta_time)
        self.door_open = self._door_motion.update(
            delta_time, self.switch_active or self.has_key or self._awakening_door_latched, self.door_open, actors,
        )

    def _holds_switch(self, actor: Player) -> bool:
        return actor.is_interacting and actor.overlaps(self.switch_bounds)

    def _fail(self, player: Player, reason: str) -> None:
        player.set_dead()
        self.failure_reason = reason
        self._failure_frames_remaining = self.FAILURE_DISPLAY_FRAMES

    def _intersects_solid(self, bounds: AABB) -> bool:
        return self.tile_map.intersects_solid(bounds, self.door_open)

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        self._draw_tiles(
            camera, layer,
            door_open=self.door_open,
            door_fraction=self._door_motion.open_fraction,
            switch_active=self.switch_active,
        )
        self.trap.draw(camera)
        if self.clone is not None:
            self._draw_echo(self.clone, camera, layer)
