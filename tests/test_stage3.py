import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import CloneState
from entities.player import Player
from stages.stage3 import Stage3
from stages.tile_map import TileMap


class Stage3Tests(unittest.TestCase):
    def setUp(self) -> None:
        map_path = Path(__file__).parents[1] / "src" / "stages" / "stage3_map.txt"
        tile_map = TileMap.from_file(map_path, 40, Stage3.TILESET_PATH)
        self.stage = Stage3(tile_map)
        self.start = tile_map.player_start_position()
        self.player = Player(
            *self.start,
            tile_map.width * tile_map.tile_size,
            tile_map.height * tile_map.tile_size,
            self.stage._is_solid_at,
        )

    def _step(self, frames: int, key: int | None = None) -> None:
        keys = frozenset() if key is None else frozenset({key})
        for _ in range(frames):
            before = self.player.x, self.player.y
            self.player.apply_input(keys, False, 1 / 60)
            self.stage.record_frame(
                keys, False, moved=before != (self.player.x, self.player.y)
            )
            self.stage.update(self.player)

    def test_short_recording_lures_the_awakened_echo_and_clears_the_level(self) -> None:
        self._step(33, pico2d.SDLK_DOWN)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_UP)
        self.assertFalse(self.stage.finish_recording(self.player))
        self.player.is_interacting = True
        self.assertTrue(self.stage.finish_recording(self.player))
        clone = self.stage.clone
        self.assertAlmostEqual(clone.recording.awakening_seconds, 15 - 113 / 60)
        self.assertFalse(self.stage.finish_recording(self.player))
        self.assertFalse(self.stage.door_open)
        self.player.move_to(*self.start)

        self._step(33, pico2d.SDLK_DOWN)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_UP)
        self._step(100, pico2d.SDLK_RIGHT)
        self.assertTrue(self.stage.switch_active)
        self.assertTrue(self.stage.door_open)
        self.assertTrue(self.stage.has_key)
        self.assertFalse(self.stage.exit_unlocked)
        self._step(30, pico2d.SDLK_DOWN)
        self._step(90, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_UP)

        self._step(900)
        self.assertIsNone(self.stage.failure_reason)
        self.assertEqual(clone.clone_state, CloneState.REMOVED)
        self.assertIsNone(self.stage.clone)
        self.assertFalse(self.stage.switch_active)
        self.assertTrue(self.stage.door_open)
        self.assertTrue(self.stage.exit_unlocked)
        self._step(30, pico2d.SDLK_DOWN)
        self._step(40, pico2d.SDLK_RIGHT)
        self._step(80, pico2d.SDLK_UP)
        self.assertTrue(self.stage.is_complete)

    def test_switch_opens_the_door_only_while_held_before_key_collection(self) -> None:
        self._step(1)
        self.player.is_interacting = True
        self.assertFalse(self.stage.finish_recording(self.player))
        self.assertFalse(self.stage.door_open)

        self._step(27, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        self.player.is_interacting = True
        self.stage.update(self.player)
        self.assertTrue(self.stage.switch_active)
        self.assertTrue(self.stage.door_open)

        self._step(100, pico2d.SDLK_RIGHT)
        self.assertFalse(self.stage.switch_active)
        self.assertFalse(self.stage.door_open)
        self.assertFalse(self.stage.has_key)

    def test_hitting_the_trap_fails_and_queues_a_restart(self) -> None:
        self.player.move_to(self.stage.trap.x, self.stage.trap.y)
        self._step(1)
        self.assertIn("가시 함정", self.stage.failure_reason)
        self._step(self.stage.FAILURE_DISPLAY_FRAMES)
        self.assertTrue(self.stage.restart_ready)
        self.assertFalse(self.stage.finish_recording(self.player))

    def test_overlap_is_safe_during_replay_but_not_after_awakening(self) -> None:
        self._step(27, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        self.player.is_interacting = True
        self.assertTrue(self.stage.finish_recording(self.player))
        self._step(792)
        self.assertIsNone(self.stage.failure_reason)
        self._step(1)
        self.assertIn("각성한 분신", self.stage.failure_reason)
