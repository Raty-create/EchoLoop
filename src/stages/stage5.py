"""A stage-wide time limit across three echo recordings and the escape."""

from __future__ import annotations

from entities.player import Player
from stages.stage4 import Stage4
from stages.tile_map import TileMap
from systems.input_recorder import LOGIC_FPS


class Stage5(Stage4):
    MAX_CLONES = 3
    TIME_LIMIT_SECONDS = 28

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        self._remaining_frames = round(self.TIME_LIMIT_SECONDS * LOGIC_FPS)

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
