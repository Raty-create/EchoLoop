"""Final relay: open the containment wing and lead an awakened echo into spikes."""

from __future__ import annotations

from camera import Camera
from entities.clone import Clone, CloneState
from entities.player import Player
from entities.trap import Trap
from stages.stage5 import Stage5
from stages.tile_map import TileMap
from switch_art import SwitchMark
from systems.input_recorder import LOGIC_FPS
from world_layer import WorldLayer


class Stage6(Stage5):
    TIME_LIMIT_SECONDS = 42
    LATCH_BARRIERS_WITH_KEY = True

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        self.linked_plates = self.switch_positions[:2]
        first, second = self.linked_plates
        self._switch_marks[first] = self._switch_marks[self._wall_tiles[0]] = SwitchMark.LINKED_A
        self._switch_marks[second] = SwitchMark.LINKED_B
        self._switch_marks[self._wall_tiles[1]] = SwitchMark.LINKED_GATE
        traps = tile_map._find_tiles(Trap.TILE)
        if len(traps) != 1:
            raise ValueError("Stage 6 requires one spike trap.")
        self.trap = Trap(*tile_map.position_for_tile(traps[0]), tile_map.tile_size)
        self.echo_disarmed = False

    @property
    def linked_pressure_count(self) -> int:
        return sum(tile in self.active_switches for tile in self.linked_plates)

    def _barrier_power(self, index: int) -> bool:
        if index == 1:
            return self.linked_pressure_count == len(self.linked_plates)
        return super()._barrier_power(index)

    @property
    def can_record(self) -> bool:
        return not self.has_key and super().can_record

    @property
    def exit_unlocked(self) -> bool:
        return self.has_key and self.echo_disarmed

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        if self.failure_reason is None and not self.is_complete and self.trap.touches(player):
            self._fail(player, "플레이어가 가시 함정에 닿았습니다")
            return
        super().update(player, delta_time)

    def _update_clone(self, clone: Clone, player: Player, delta_time: float) -> None:
        super()._update_clone(clone, player, delta_time)
        if self.trap.touches(clone):
            self.echo_disarmed |= clone.clone_state is CloneState.CHASE
            clone.remove()

    def _draw_map(self, camera: Camera | None, layer: WorldLayer | None) -> None:
        super()._draw_map(camera, layer)
        self.trap.draw(camera)
