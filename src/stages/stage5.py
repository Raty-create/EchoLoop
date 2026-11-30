"""A player-only sequence puzzle leading into an echo relay."""

from __future__ import annotations

from camera import Camera
from clue_document import ClueDocument, draw_clue_desk
from entities.player import Player
from entities.sequence_switch import SequenceSwitch
from perspective import PerspectiveView
from stages.stage4 import Stage4
from stages.tile_map import TileMap
from switch_art import SwitchMark
from systems.collision import centered_bounds
from world_layer import WorldLayer


class Stage5(Stage4):
    MAX_CLONES = 3
    # Like stage 4, stage 5 shows its barriers with the exit door art.
    BARRIERS_USE_DOOR_ART = True
    SEQUENCE_MARKS = (SwitchMark.DIAMOND, SwitchMark.RING, SwitchMark.TRIANGLE, SwitchMark.SQUARE)
    DOCUMENTS = {
        "?": ClueDocument("센서 교정 일지", (
            "마름모 발판을 누른 직후에 고리 발판을 밟는다.",
            "두 입력 사이에는 다른 기호를 넣지 않는다.",
        )),
        "!": ClueDocument("출입 회로 검수표", (
            "세모와 네모는 연달아 입력한다.",
            "이 두 기호 중 먼저 입력하는 것은 세모다.",
        )),
        "%": ClueDocument("교대 근무 인수인계", (
            "회로 기록에서 고리는 세모보다 먼저 나왔다.",
            "나머지 순서는 교정 일지와 검수표를 대조할 것.",
        )),
    }

    def __init__(self, tile_map: TileMap) -> None:
        sequence_tiles = tuple(tile_map._find_tiles(marker) for marker in tile_map.SEQUENCE_SWITCHES)
        if any(sequence_tiles) and any(len(tiles) != 1 for tiles in sequence_tiles):
            raise ValueError("A sequence requires one button for each step.")
        self.sequence_tiles = tuple(tile for tiles in sequence_tiles for tile in tiles)
        super().__init__(tile_map, alternate_switches=self.sequence_tiles[:1])
        self.sequence = None
        self.open_document: ClueDocument | None = None
        pads = tile_map._find_tiles(tile_map.RECORDING_PAD)
        if len(pads) > 1 or (pads and not self.sequence_tiles):
            raise ValueError("A sequence may be followed by one recording pad.")
        self.recording_pad = pads[0] if pads else None
        self._recording_pad_bounds = tile_map.interaction_bounds(pads[0]) if pads else None
        self.recording_ready = self.recording_pad is None
        self._desks = {
            tile_map.position_for_tile(tile): document
            for marker, document in self.DOCUMENTS.items()
            for tile in tile_map._find_tiles(marker)
        }
        if self.sequence_tiles:
            if self.sequence_tiles[0] != self.switch_positions[0]:
                raise ValueError("The sequence controls the first barrier.")
            self.sequence = SequenceSwitch(tuple(map(tile_map.interaction_bounds, self.sequence_tiles)))
            self._switch_marks.update(zip(self.sequence_tiles, self.SEQUENCE_MARKS))
            self._switch_marks[self._wall_tiles[0]] = SwitchMark.SEQUENCE_GATE
            if len(self._desks) != len(self.DOCUMENTS):
                raise ValueError("The sequence puzzle needs one desk for each document.")
        if self.recording_pad is not None:
            self._switch_marks[self.recording_pad] = SwitchMark.ROUTER

    @property
    def can_record(self) -> bool:
        return self.recording_ready and super().can_record

    def restore_recording_checkpoint(self, previous: Stage5) -> bool:
        """Keep the solved sequence when a later echo ends the attempt."""
        if self.recording_pad is None or not previous.recording_ready:
            return False
        self.recording_start = previous.recording_start
        self.recording_ready = True
        self.sequence = previous.sequence
        self.walls = (previous.wall, *self.walls[1:])
        self.active_switches = frozenset((*self.sequence_tiles, self.recording_pad))
        return True

    def nearby_desk(self, player: Player) -> tuple[tuple[float, float], ClueDocument] | None:
        if self.open_document is not None or self.failure_reason is not None or self.is_complete:
            return None
        half = self.tile_map.tile_size * 0.8
        return next(
            ((position, document) for position, document in self._desks.items()
             if player.overlaps(centered_bounds(*position, half, half))),
            None,
        )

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
        if self.recording_pad is not None and self.sequence.is_complete:
            if not self.recording_ready and player.overlaps(self._recording_pad_bounds):
                self.recording_start = player.x, player.y
                self.recording_ready = True
            if self.recording_ready:
                active |= {self.recording_pad}
        return (active - {self.sequence_tiles[0]}) | frozenset(
            self.sequence_tiles[index] for index in self.sequence.entered
        )

    def _barrier_power(self, index: int, active: frozenset[tuple[int, int]]) -> bool:
        if index == 0 and self.sequence is not None:
            return self.sequence.is_complete
        return super()._barrier_power(index, active)

    def _draw_map(self, camera: Camera | None, layer: WorldLayer | None) -> None:
        super()._draw_map(camera, layer)
        for x, y in self._desks:
            screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
            view = camera if isinstance(camera, PerspectiveView) else None
            args = (screen_x, screen_y, self.tile_map.tile_size / 40, view)
            if layer is None:
                draw_clue_desk(*args)
            else:
                layer.add(y - self.tile_map.tile_size / 2, draw_clue_desk, *args)
