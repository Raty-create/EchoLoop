"""A stage-wide time limit across three echo recordings and the escape."""

from __future__ import annotations

from camera import Camera
from entities.player import Player
from entities.sequence_switch import SequenceSwitch
from stages.stage4 import Stage4
from stages.tile_map import TileMap
from switch_art import SwitchMark, draw_sequence_clue
from systems.input_recorder import LOGIC_FPS
from world_layer import WorldLayer


class Stage5(Stage4):
    MAX_CLONES = 3
    TIME_LIMIT_SECONDS = 28
    SEQUENCE_MARKS = (SwitchMark.DIAMOND, SwitchMark.TRIANGLE, SwitchMark.SQUARE)

    def __init__(self, tile_map: TileMap) -> None:
        sequence_tiles = tuple(tile_map._find_tiles(marker) for marker in tile_map.SEQUENCE_SWITCHES)
        if any(sequence_tiles) and any(len(tiles) != 1 for tiles in sequence_tiles):
            raise ValueError("A sequence requires one button for each step.")
        self.sequence_tiles = tuple(tile for tiles in sequence_tiles for tile in tiles)
        super().__init__(tile_map, alternate_switches=self.sequence_tiles[:1])
        self.sequence = None
        self._sequence_clues = []
        if self.sequence_tiles:
            if self.sequence_tiles[0] != self.switch_positions[0]:
                raise ValueError("The sequence controls the first barrier.")
            self.sequence = SequenceSwitch(tuple(map(tile_map.interaction_bounds, self.sequence_tiles)))
            self._switch_marks.update(zip(self.sequence_tiles, self.SEQUENCE_MARKS))
            self._switch_marks[self._wall_tiles[0]] = SwitchMark.SEQUENCE_GATE
            for marker, before, after in zip("?!", self.SEQUENCE_MARKS, self.SEQUENCE_MARKS[1:]):
                locations = tile_map._find_tiles(marker)
                if len(locations) != 1:
                    raise ValueError("Each sequence clue needs one map location.")
                self._sequence_clues.append((locations[0], before, after))
        self._remaining_frames = round(self.TIME_LIMIT_SECONDS * LOGIC_FPS)

    def finish_recording(self, player: Player) -> bool:
        first_wall = self.wall
        if not super().finish_recording(player):
            return False
        if self.sequence is not None:
            if self.sequence.is_complete:
                self.walls = (first_wall, *self.walls[1:])
                self.active_switches = frozenset(self.sequence_tiles)
            else:
                self.sequence.reset()
        return True

    def _update_switches(self, actors: tuple[Player, ...]) -> frozenset[tuple[int, int]]:
        active = super()._update_switches(actors)
        if self.sequence is None:
            return active
        player = actors[0]
        self.sequence.update(player)
        return (active - {self.sequence_tiles[0]}) | frozenset(
            self.sequence_tiles[index] for index in self.sequence.entered
        )

    def _barrier_power(self, index: int) -> bool:
        if index == 0 and self.sequence is not None:
            return self.sequence.is_complete
        return super()._barrier_power(index)

    @property
    def remaining_seconds(self) -> float:
        return self._remaining_frames / LOGIC_FPS

    def _draw_map(self, camera: Camera | None, layer: WorldLayer | None) -> None:
        super()._draw_map(camera, layer)
        for tile, before, after in self._sequence_clues:
            x, y = self.tile_map.position_for_tile(tile)
            screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
            draw_sequence_clue(screen_x, screen_y, self.tile_map.tile_size / 40, before, after)

    def update(self, player: Player, delta_time: float = 1.0 / LOGIC_FPS) -> None:
        if self.failure_reason is not None or self.is_complete:
            super().update(player, delta_time)
            return
        self._remaining_frames -= 1
        super().update(player, delta_time)
        if self._remaining_frames == 0 and not self.is_complete and self.failure_reason is None:
            self._fail(player, "제한 시간이 지났습니다")
