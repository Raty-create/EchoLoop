import sys
import unittest
from pathlib import Path

import pico2d

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from stages.stage4 import Stage4
from stages.tile_map import TileMap


class Stage4Tests(unittest.TestCase):
    def setUp(self) -> None:
        path = Path(__file__).parents[1] / "src" / "stages" / "stage4_map.txt"
        tile_map = TileMap.from_file(path, 40)
        self.stage = Stage4(tile_map)
        self.spawn = tile_map.player_start_position()
        self.player = Player(*self.spawn, 1120, 680, self.stage.intersects_solid)

    def _walk(self, frames: int, key: int | None = None) -> None:
        keys = frozenset() if key is None else frozenset((key,))
        for _ in range(frames):
            previous = self.player.x, self.player.y
            self.player.apply_input(keys, False, 1 / 60)
            self.stage.record_frame(keys, False, (self.player.x, self.player.y) != previous)
            self.stage.update(self.player)

    def _save_switch_recording(self) -> None:
        self.player.is_interacting = True
        self.assertTrue(self.stage.finish_recording(self.player))
        self.player.move_to(*self.spawn)

    def test_unpowered_wall_blocks_the_only_gap(self) -> None:
        self._walk(1, pico2d.SDLK_UP)
        self._walk(110, pico2d.SDLK_RIGHT)
        self.assertLess(self.player.x, self.stage.wall.x)
        self.assertFalse(self.stage.wall.is_open)

    def test_two_recordings_replay_in_sync_and_open_separate_barriers(self) -> None:
        self.assertFalse(self.stage.finish_recording(self.player))
        self._walk(1, pico2d.SDLK_UP)
        self._walk(20, pico2d.SDLK_RIGHT)
        self._walk(20, pico2d.SDLK_DOWN)
        self._save_switch_recording()
        first_recording = self.stage.clones[0].recording

        self._walk(1, pico2d.SDLK_UP)
        self._walk(110, pico2d.SDLK_RIGHT)
        self._walk(20, pico2d.SDLK_DOWN)
        self.assertTrue(self.stage.wall.is_open)
        self.assertFalse(self.stage.door_open)
        self._save_switch_recording()

        first, second = self.stage.clones
        self.assertIs(first.recording, first_recording)
        self.assertEqual((first.replay_frame, second.replay_frame), (0, 0))
        self.assertLess(second.recording.awakening_seconds, first.recording.awakening_seconds)
        self.assertFalse(self.stage.can_record)
        self.assertFalse(self.stage.wall.is_open)

        self._walk(1, pico2d.SDLK_UP)
        self._walk(220, pico2d.SDLK_RIGHT)
        self.assertTrue(self.stage.wall.is_open)
        self.assertTrue(self.stage.door_open)
        self.assertEqual(self.stage.active_switches, frozenset(self.stage.switch_positions))
        self.assertTrue(self.stage.has_key)
        self.assertTrue(self.stage.is_complete)
