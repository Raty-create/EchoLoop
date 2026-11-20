"""A stage-wide time limit across three echo recordings and the escape."""

from __future__ import annotations

from entities.player import Player
from entities.sequence_switch import SequenceSwitch
from stages.stage4 import Stage4
from stages.tile_map import TileMap
from switch_art import SwitchMark
from systems.input_recorder import LOGIC_FPS


class Stage5(Stage4):
    MAX_CLONES = 3
    TIME_LIMIT_SECONDS = 28

    def __init__(self, tile_map: TileMap) -> None:
        sequence_tiles = tuple(tile_map._find_tiles(marker) for marker in tile_map.SEQUENCE_SWITCHES)
        if any(sequence_tiles) and any(len(tiles) != 1 for tiles in sequence_tiles):
            raise ValueError("A sequence requires one button for each step.")
        self.sequence_tiles = tuple(tile for tiles in sequence_tiles for tile in tiles)
        super().__init__(tile_map, alternate_switches=self.sequence_tiles[:1])
        self.sequence = None
        if self.sequence_tiles:
            first, second = self.sequence_tiles
            if first != self.switch_positions[0]:
                raise ValueError("The sequence controls the first barrier.")
            self.sequence = SequenceSwitch(tuple(map(tile_map.interaction_bounds, self.sequence_tiles)))
            self._switch_marks[first] = SwitchMark.SEQUENCE_ONE
            self._switch_marks[second] = SwitchMark.SEQUENCE_TWO
            self._switch_marks[self._wall_tiles[0]] = SwitchMark.SEQUENCE_GATE
        self._remaining_frames = round(self.TIME_LIMIT_SECONDS * LOGIC_FPS)

    def finish_recording(self, player: Player) -> bool:
        if not super().finish_recording(player):
            return False
        if self.sequence is not None:
            self.sequence.reset()
        return True

    def _update_switches(self, actors: tuple[Player, ...]) -> frozenset[tuple[int, int]]:
        active = super()._update_switches(actors)
        if self.sequence is None:
            return active
        self.sequence.update(actors)
        return (active - {self.sequence_tiles[0]}) | frozenset(
            self.sequence_tiles[:self.sequence.progress]
        )

    def _barrier_power(self, index: int) -> bool:
        if index == 0 and self.sequence is not None:
            return self.sequence.is_complete
        return super()._barrier_power(index)

    @property
    def remaining_seconds(self) -> float:
        return self._remaining_frames / LOGIC_FPS

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        if self.failure_reason is not None or self.is_complete:
            super().update(player, delta_time)
            return
        self._remaining_frames -= 1
        super().update(player, delta_time)
        if self._remaining_frames == 0 and not self.is_complete and self.failure_reason is None:
            self._fail(player, "제한 시간이 지났습니다")
