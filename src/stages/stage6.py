"""Final relay: open the containment wing and lead an awakened echo into spikes."""

from __future__ import annotations

from camera import Camera
from clue_document import ClueDocument
from entities.clone import Clone, CloneState
from entities.player import Player
from entities.trap import Trap
from stages.stage5 import Stage5
from stages.tile_map import TileMap
from switch_art import SwitchMark
from systems.input_recorder import LOGIC_FPS
from world_layer import WorldLayer


class Stage6(Stage5):
    LATCH_BARRIERS_WITH_KEY = True
    DOCUMENTS = {
        "?": ClueDocument("전원 전환 절차", (
            "압력판 A와 B를 누른 상태에서만 전환할 수 있다.",
            "전환 시점에는 C가 비어 있어야 한다.",
            "전환기를 Space로 조작한 뒤 C를 누르면 문이 열린다.",
            "분신 기록을 저장하면 전환기는 초기화된다.",
        )),
    }

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        self.linked_plates = self.switch_positions[:2]
        first, second = self.linked_plates
        self._switch_marks[first] = self._switch_marks[self._wall_tiles[0]] = SwitchMark.LINKED_A
        self._switch_marks[second] = SwitchMark.LINKED_B
        self._switch_marks[self._wall_tiles[1]] = SwitchMark.LINKED_GATE
        routers = tile_map._find_tiles(tile_map.POWER_ROUTER)
        if len(routers) != 1:
            raise ValueError("Stage 6 requires one power router.")
        self.router_tile = routers[0]
        self.router_bounds = tile_map.interaction_bounds(self.router_tile)
        self._switch_marks[self.router_tile] = SwitchMark.ROUTER
        self._switch_marks[self.switch_positions[-1]] = SwitchMark.LINKED_C
        self._switch_marks[tile_map._find_tiles(tile_map.DOOR)[0]] = SwitchMark.ROUTER
        self.route_transferred = False
        self.router_feedback: str | None = None
        self._router_held = False
        if len(self.traps) != 1:
            raise ValueError("Stage 6 requires one spike trap.")
        self.trap = self.traps[0]
        self.echo_disarmed = False

    @property
    def linked_pressure_count(self) -> int:
        return sum(tile in self.active_switches for tile in self.linked_plates)

    def _barrier_switches(self, index: int) -> tuple[tuple[int, int], ...]:
        if index == 1:
            return self.linked_plates
        return super()._barrier_switches(index)

    def _barrier_power(self, index: int, active: frozenset[tuple[int, int]]) -> bool:
        powered = super()._barrier_power(index, active)
        if index == len(self.walls):
            return self.route_transferred and powered
        return self.route_transferred or powered

    def finish_recording(self, player: Player) -> bool:
        if not super().finish_recording(player):
            return False
        self.route_transferred = False
        self.router_feedback = None
        self._router_held = player.is_interacting
        return True

    def _update_switches(self, actors: tuple[Player, ...]) -> frozenset[tuple[int, int]]:
        active = super()._update_switches(actors)
        player = actors[0]
        pressed = player.is_interacting and not self._router_held
        self._router_held = player.is_interacting
        if pressed and not self.route_transferred and player.overlaps(self.router_bounds):
            if not all(plate in active for plate in self.linked_plates):
                self.router_feedback = "전환 실패  ·  A와 B가 동시에 눌려 있어야 합니다"
            elif self.switch_positions[-1] in active:
                self.router_feedback = "전환 실패  ·  C가 눌리기 전에 전원을 전환하세요"
            else:
                self.route_transferred = True
                self.router_feedback = None
        return active | {self.router_tile} if self.route_transferred else active

    @property
    def can_record(self) -> bool:
        return not self.has_key and super().can_record

    @property
    def exit_unlocked(self) -> bool:
        return self.has_key and self.echo_disarmed

    def _echo_trapped(self, clone: Clone) -> None:
        self.echo_disarmed |= clone.clone_state is CloneState.CHASE
