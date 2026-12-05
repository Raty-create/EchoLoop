"""Final relay: four plates, three echoes, a vault, and an echo lured into spikes."""

from __future__ import annotations

from clue_document import ClueDocument
from entities.clone import Clone, CloneState
from entities.player import Player
from stages.journals import JOURNALS
from stages.stage5 import Stage5
from stages.tile_map import TileMap
from switch_art import SwitchMark


class Stage6(Stage5):
    """Combine the player-only sequence with a relay that needs more plates than echoes.

    Barriers, from west to east: the sequence gate, the linked gate (plates A and B
    together), the vault gate (diamond plate) and the exit-wing door (plate C, only
    after the player transferred power at the router while A and B were held and C
    was empty). Keys no longer hold barriers open, so one echo has to cover two plates.
    """

    JOURNAL = JOURNALS[6]
    VAULT_PLATES = 1
    EXIT_PLATES = 1
    SEQUENCE_MARKS = (SwitchMark.SQUARE, SwitchMark.DIAMOND, SwitchMark.TRIANGLE, SwitchMark.RING)
    DOCUMENTS = {
        "?": ClueDocument("기호 회로 정비 메모", (
            "마름모와 세모는 서로 붙어서 입력된다.",
            "그 둘 중에서는 마름모가 먼저다.",
        )),
        "!": ClueDocument("야간 점검 기록", (
            "고리는 네모보다 나중에 입력된다.",
            "고리와 네모 사이에는 다른 기호가 끼어 있다.",
        )),
        "%": ClueDocument("봉쇄동 중계 규정", (
            "연동 장벽은 A와 B가 함께 눌린 동안만 열린다.",
            "전환기는 A·B가 눌리고 C가 빈 순간에만 작동한다.",
            "C는 전원이 넘어온 뒤에만 출구동 문을 연다.",
            "금고 문은 마름모 발판이 눌린 동안만 열린다.",
            "각성 순간 밟고 있던 발판의 문은 그 라운드 내내 열린다.",
            "출구는 열쇠 둘과 가시에 쓰러진 추격 분신을 요구한다.",
            "분신은 셋뿐이다. 새 기록은 열쇠와 전환을 되돌린다.",
        )),
    }

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        plates = sorted(tile_map._find_tiles(tile_map.SWITCH))
        vault_plates = tile_map._find_tiles(tile_map.DIAMOND_PLATE)
        routers = tile_map._find_tiles(tile_map.POWER_ROUTER)
        if self.sequence is None or self.recording_pad is None:
            raise ValueError("Stage 6 starts with a sequence and a recording pad.")
        if len(plates) != 3 or len(vault_plates) != self.VAULT_PLATES or len(routers) != 1:
            raise ValueError("Stage 6 requires plates A, B and C, one vault plate and one router.")
        if len(self.traps) != 1:
            raise ValueError("Stage 6 requires one spike trap.")
        self.linked_plates = tuple(plates[:2])
        self.exit_plate = plates[2]
        self.vault_plate = vault_plates[0]
        self.router_tile = routers[0]
        self.router_bounds = tile_map.interaction_bounds(self.router_tile)
        self.trap = self.traps[0]
        door = tile_map._find_tiles(tile_map.DOOR)[0]
        first, second = self.linked_plates
        _, linked_gate, vault_gate = self._wall_tiles
        self._switch_marks.update({
            first: SwitchMark.LINKED_A,
            second: SwitchMark.LINKED_B,
            linked_gate: SwitchMark.LINKED_GATE,
            self.vault_plate: SwitchMark.PRESSURE_DIAMOND,
            vault_gate: SwitchMark.PRESSURE_DIAMOND,
            self.exit_plate: SwitchMark.LINKED_C,
            door: SwitchMark.LINKED_C,
            self.router_tile: SwitchMark.ROUTER,
        })
        self.route_transferred = False
        self.router_feedback: str | None = None
        self._router_held = False
        self.echo_disarmed = False

    def _controls_match(self, switches: int, echo_switches: int, walls: int, doors: int) -> bool:
        # The sequence gate, the linked gate and the vault gate, then the exit door.
        return echo_switches == 2 + self.VAULT_PLATES + self.EXIT_PLATES and walls == 3 and doors == 1

    @property
    def linked_pressure_count(self) -> int:
        return sum(tile in self.active_switches for tile in self.linked_plates)

    def _barrier_switches(self, index: int) -> tuple[tuple[int, int], ...]:
        if index == 0:
            return super()._barrier_switches(index)
        if index == 1:
            return self.linked_plates
        if index == 2:
            return (self.vault_plate,)
        return (self.exit_plate,)

    def _barrier_power(self, index: int, active: frozenset[tuple[int, int]]) -> bool:
        powered = super()._barrier_power(index, active)
        if index == len(self.walls):
            return self.route_transferred and powered
        return powered

    def finish_recording(self, player: Player) -> bool:
        if not super().finish_recording(player):
            return False
        self.route_transferred = False
        self.router_feedback = None
        self._router_held = player.is_interacting
        self.echo_disarmed = False
        return True

    def _update_switches(self, actors: tuple[Player, ...]) -> frozenset[tuple[int, int]]:
        active = super()._update_switches(actors)
        player = actors[0]
        pressed = player.is_interacting and not self._router_held
        self._router_held = player.is_interacting
        if pressed and not self.route_transferred and player.overlaps(self.router_bounds):
            if not all(plate in active for plate in self.linked_plates):
                self.router_feedback = "전환 실패  ·  A와 B가 동시에 눌려 있어야 합니다"
            elif self.exit_plate in active:
                self.router_feedback = "전환 실패  ·  전환하는 순간 C는 비어 있어야 합니다"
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
