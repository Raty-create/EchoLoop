"""Stage 2 cooperative echo state."""

from __future__ import annotations

from enum import Enum, auto

from camera import Camera
from entities.clone import Clone
from entities.door_motion import DoorMotion
from entities.player import Player
from stages.tile_map import TileMap
from world_layer import WorldLayer
from systems.collision import AABB
from systems.input_recorder import InputRecorder


class Stage2Phase(Enum):
    """Round phases for the cooperative tutorial stage."""

    RECORDING = auto()
    REPLAY = auto()


class Stage2:
    """Manage the key, switch, door, and echo rounds for stage 2."""

    MAX_CLONES = 1

    def __init__(self, tile_map: TileMap) -> None:
        self.tile_map = tile_map
        self.tile_map.update_exit(False)
        self.has_key = False
        self.is_complete = False
        switches = tile_map._find_tiles(tile_map.SWITCH)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != 1 or len(doors) != 1:
            raise ValueError("Stage 2 must contain exactly one switch and door.")
        self.switch_position = switches[0]
        self.switch_bounds = tile_map.interaction_bounds(self.switch_position)
        self.door_position = doors[0]
        self._door_motion = DoorMotion(tile_map.bounds_for_tile(self.door_position))
        self.switch_active = False
        self.door_open = False

        self.phase = Stage2Phase.RECORDING
        self.round_number = 1
        self.clones: list[Clone] = []
        self.recorder = InputRecorder()

    @property
    def can_add_clone(self) -> bool:
        """Return whether the current round may still create another echo."""
        return len(self.clones) < self.MAX_CLONES

    def record_frame(
        self,
        pressed_keys: set[int] | frozenset[int],
        interacting: bool,
        moved: bool,
    ) -> None:
        """Record one fixed frame while another echo slot is available."""
        if self.can_add_clone:
            self.recorder.record_frame(pressed_keys, interacting, moved)

    def finish_recording(self, player: Player) -> bool:
        """Create an echo from the recorded inputs and restart the map for replay."""
        if not self.can_add_clone or self.recorder.frame_count == 0:
            return False

        recording = self.recorder.finish(end_interacting=player.is_interacting)
        self.clones.append(
            Clone(
                recording,
                *self.tile_map.player_start_position(),
                self.tile_map.width * self.tile_map.tile_size,
                self.tile_map.height * self.tile_map.tile_size,
                self._intersects_solid,
            )
        )
        self.phase = Stage2Phase.REPLAY
        self.round_number += 1
        self.has_key = False
        self.switch_active = False
        self.door_open = False
        self._door_motion.reset()
        self.tile_map.update_exit(False)
        return True

    def reset(self) -> None:
        """Discard every recording and echo, then restart from round one."""
        self.clones.clear()
        self.recorder.clear()
        self.phase = Stage2Phase.RECORDING
        self.round_number = 1
        self.has_key = False
        self.switch_active = False
        self.door_open = False
        self._door_motion.reset()
        self.tile_map.update_exit(False)
        self.is_complete = False

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        """Advance echoes and update the switch, door, key, and exit."""
        self.tile_map.update(delta_time)
        for clone in self.clones:
            clone.update(delta_time)

        actors = (player, *self.clones)
        self.switch_active = any(self.switch_active_for(actor) for actor in actors)
        self.door_open = self._door_motion.update(
            delta_time, self.switch_active, self.door_open, actors,
        )

        if not self.has_key and player.overlaps(self.tile_map.key_bounds):
            self.has_key = True

        self.tile_map.update_exit(self.has_key, delta_time)
        if self.has_key and player.overlaps(self.tile_map.exit_bounds):
            self.is_complete = True

    def switch_active_for(self, actor: Player) -> bool:
        """Return whether an actor is holding the switch interaction nearby."""
        return actor.is_interacting and actor.overlaps(self.switch_bounds)

    def _intersects_solid(self, bounds: AABB) -> bool:
        """Use the current door state for clone collision."""
        return self.tile_map.intersects_solid(bounds, self.door_open)

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        """Draw stage 2, its echoes, and its current objective state."""
        self.tile_map.draw(
            key_collected=self.has_key,
            exit_unlocked=self.has_key,
            door_open=self.door_open,
            door_fraction=self._door_motion.open_fraction,
            switch_active=self.switch_active,
            camera=camera,
            layer=layer,
        )
        for clone in self.clones:
            if layer is None:
                clone.draw(camera)
            else:
                layer.actor(clone, camera)
