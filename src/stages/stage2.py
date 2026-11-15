"""Stage 2 cooperative echo state."""

from __future__ import annotations

import math
from enum import Enum, auto

from camera import Camera
from entities.clone import Clone
from entities.player import Player
from stages.tile_map import TileMap
from systems.input_recorder import InputRecorder


class Stage2Phase(Enum):
    """Round phases for the cooperative tutorial stage."""

    RECORDING = auto()
    REPLAY = auto()


class Stage2:
    """Manage the key, switch, door, and echo rounds for stage 2."""

    INTERACTION_RADIUS = 18.0
    MAX_CLONES = 1

    def __init__(self, tile_map: TileMap) -> None:
        self.tile_map = tile_map
        self.has_key = False
        self.is_complete = False
        switches = tile_map._find_tiles(tile_map.SWITCH)
        doors = tile_map._find_tiles(tile_map.DOOR)
        if len(switches) != 1 or len(doors) != 1:
            raise ValueError("Stage 2 must contain exactly one switch and door.")
        self.switch_position = switches[0]
        self.door_position = doors[0]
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
        """Create an echo from this round and restart the map for replay.

        Stage 2 is the cooperation tutorial, so a recording may only be
        finished while the player is holding the switch. This guarantees the
        new echo will replay a route that ends on the switch and keeps the
        stage solvable with its single echo slot.
        """
        if not self.can_add_clone or self.recorder.frame_count == 0:
            return False
        if not self.switch_active_for(player):
            return False

        # Space may have been pressed after the last recorded update. Add a
        # final hold frame so the echo always ends playback on the switch.
        if not self.recorder.frames[-1].interacting:
            self.recorder.record_frame(frozenset(), True, moved=False)

        recording = self.recorder.finish()
        self.clones.append(
            Clone(
                recording,
                *self.tile_map.player_start_position(),
                self.tile_map.width * self.tile_map.tile_size,
                self.tile_map.height * self.tile_map.tile_size,
                self._is_solid_at,
            )
        )
        self.phase = Stage2Phase.REPLAY
        self.round_number += 1
        self.has_key = False
        self.door_open = False
        return True

    def reset(self) -> None:
        """Discard every recording and echo, then restart from round one."""
        self.clones.clear()
        self.recorder.clear()
        self.phase = Stage2Phase.RECORDING
        self.round_number = 1
        self.has_key = False
        self.door_open = False
        self.is_complete = False

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        """Advance echoes and update the switch, door, key, and exit."""
        self.tile_map.update(delta_time)
        for clone in self.clones:
            clone.update(delta_time)

        self.door_open = self.switch_active_for(player) or any(
            self.switch_active_for(clone) for clone in self.clones
        )

        if not self.has_key and self._near_tile(player, self.tile_map.key_position):
            self.has_key = True

        if self.has_key and self._near_tile(player, self.tile_map.exit_position):
            self.is_complete = True

    def switch_active_for(self, actor: Player) -> bool:
        """Return whether an actor is holding the switch interaction nearby."""
        return actor.is_interacting and self._near_tile(actor, self.switch_position)

    def _near_tile(self, actor: Player, tile: tuple[int, int]) -> bool:
        target_x, target_y = self.tile_map.position_for_tile(tile)
        return math.hypot(actor.x - target_x, actor.y - target_y) <= self.INTERACTION_RADIUS

    def _is_solid_at(self, x: float, y: float) -> bool:
        """Use the current door state for clone collision."""
        return self.tile_map.is_solid_at(x, y, self.door_open)

    def draw(self, camera: Camera | None = None) -> None:
        """Draw stage 2, its echoes, and its current objective state."""
        self.tile_map.draw(
            key_collected=self.has_key,
            exit_unlocked=self.has_key,
            door_open=self.door_open,
            switch_active=self.door_open,
            camera=camera,
        )
        for clone in self.clones:
            clone.draw(camera)
