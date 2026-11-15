import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import Clone, CloneState
from entities.player import Player
from stages.tile_map import TileMap
from systems.input_recorder import InputFrame, Recording


class CloneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def _clone(self, recording: Recording) -> Clone:
        return Clone(
            recording,
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
            self.tile_map.is_solid_at,
        )

    def test_clone_uses_blue_sheet(self) -> None:
        self.assertEqual(Clone.SPRITE_SHEET_PATH.name, "clone_blue_sheet.png")
        self.assertTrue(Clone.SPRITE_SHEET_PATH.exists())

    def test_clone_replays_the_same_path_as_the_player(self) -> None:
        frames = tuple(
            InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True)
            for _ in range(60)
        )
        recording = Recording(frames)
        clone = self._clone(recording)
        player = Player(
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
            self.tile_map.is_solid_at,
        )

        for frame in recording.frames:
            player.apply_input(frame.pressed_keys, frame.interacting, 1 / 60)
            clone.update(1 / 60)

        self.assertEqual((clone.x, clone.y), (player.x, player.y))
        self.assertEqual(clone.direction, player.direction)
        self.assertTrue(clone.replay_finished)

    def test_clone_stops_moving_after_playback(self) -> None:
        recording = Recording(
            (InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True),)
        )
        clone = self._clone(recording)
        clone.update(1 / 60)
        stopped_x = clone.x

        clone.update(1 / 60)
        clone.update(1 / 60)

        self.assertEqual(clone.x, stopped_x)

    def test_clone_keeps_the_final_interaction_after_playback(self) -> None:
        recording = Recording((InputFrame(frozenset(), True, False),))
        clone = self._clone(recording)

        clone.update(1 / 60)
        clone.update(1 / 60)

        self.assertTrue(clone.is_interacting)
        self.assertTrue(clone.replay_finished)

    def test_removed_clone_stops_replaying(self) -> None:
        recording = Recording(
            (InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True),)
        )
        clone = self._clone(recording)
        start_x = clone.x

        clone.remove()
        clone.update(1 / 60)

        self.assertEqual(clone.clone_state, CloneState.REMOVED)
        self.assertEqual(clone.x, start_x)


if __name__ == "__main__":
    unittest.main()
