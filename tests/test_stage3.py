import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import Clone, CloneState
from entities.player import Player
from stages.stage3 import Stage3
from stages.tile_map import TileMap
from systems.input_recorder import InputFrame, Recording


class Stage3Tests(unittest.TestCase):
    def setUp(self) -> None:
        map_path = Path(__file__).parent / "fixtures" / "stage3_map.txt"
        tile_map = TileMap.from_file(map_path, 40, Stage3.TILESET_PATH)
        self.stage = Stage3(tile_map)
        self.start = tile_map.player_start_position()
        self.player = Player(
            *self.start,
            tile_map.width * tile_map.tile_size,
            tile_map.height * tile_map.tile_size,
            self.stage._intersects_solid,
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
        self._step(29, pico2d.SDLK_DOWN)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_UP)
        self.player.is_interacting = True
        self.assertTrue(self.stage.finish_recording(self.player))
        clone = self.stage.clone
        self.assertAlmostEqual(clone.recording.awakening_seconds, 15 - 109 / 60)
        self.assertFalse(self.stage.finish_recording(self.player))
        self.assertFalse(self.stage.door_open)
        self.player.move_to(*self.start)

        self._step(29, pico2d.SDLK_DOWN)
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

        for _ in range(900):
            self._step(1)
            if self.stage.echo_disarmed:
                break
        self.assertIsNone(self.stage.failure_reason)
        self.assertIs(clone.clone_state, CloneState.DEAD)
        self.assertIsNone(self.stage.clone)
        self.assertFalse(self.stage.switch_active)
        self.assertTrue(self.stage.door_open)
        self.assertTrue(self.stage.exit_unlocked)
        self._step(30, pico2d.SDLK_DOWN)
        self._step(40, pico2d.SDLK_RIGHT)
        self.assertIs(clone.clone_state, CloneState.REMOVED)
        self._step(84, pico2d.SDLK_UP)
        self.assertTrue(self.stage.is_complete)

    def test_switch_opens_the_door_only_while_held_before_key_collection(self) -> None:
        self._step(1)
        self.player.is_interacting = True
        self.stage.update(self.player)
        self.assertFalse(self.stage.door_open)

        self._step(31, pico2d.SDLK_UP)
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
        self.player.move_to(self.stage.trap.x, self.stage.trap.y - Player.SPRITE_FOOT_OFFSET)
        self._step(1)
        self.assertIn("가시 함정", self.stage.failure_reason)
        self._step(self.stage.FAILURE_DISPLAY_FRAMES)
        self.assertTrue(self.stage.restart_ready)
        self.assertFalse(self.stage.finish_recording(self.player))

    def test_door_stays_open_if_echo_awakens_during_a_plate_press(self) -> None:
        x, y = self.stage.tile_map.position_for_tile(self.stage.switch_position)
        recording = Recording((InputFrame(frozenset(), True),))
        clone = Clone(recording, x, y - Clone.SPRITE_FOOT_OFFSET, 1440, 880, self.stage._intersects_solid)
        clone._elapsed_frames = clone._awakening_frame - 20
        self.stage.clone = clone
        self._step(20)
        self.assertIs(clone.clone_state, CloneState.CHASE)
        self.assertFalse(self.stage.switch_active)
        self._step(30)
        self.assertFalse(clone.overlaps(self.stage.switch_bounds))
        self.assertFalse(self.stage.has_key)
        self.assertTrue(self.stage.door_open)
        self.assertEqual(self.stage._door_motion.open_fraction, 1.0)

    def test_stepping_off_on_the_awakening_frame_does_not_latch(self) -> None:
        _, right, bottom, top = self.stage.switch_bounds
        x = right + Clone.COLLISION_WIDTH / 2 - 1
        y = (bottom + top) / 2 - Clone.SPRITE_FOOT_OFFSET
        recording = Recording((InputFrame(frozenset({pico2d.SDLK_RIGHT}), True),))
        clone = Clone(recording, x, y, 1440, 880, self.stage._intersects_solid)
        clone._elapsed_frames = clone._awakening_frame - 1
        self.stage.clone = clone
        self.assertTrue(clone.overlaps(self.stage.switch_bounds))
        self._step(1)
        self.assertIs(clone.clone_state, CloneState.CHASE)
        self.assertFalse(clone.overlaps(self.stage.switch_bounds))
        self.assertFalse(self.stage.door_open)

    def test_overlap_is_safe_during_replay_but_not_after_awakening(self) -> None:
        self._step(31, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        self.player.is_interacting = True
        self.assertTrue(self.stage.finish_recording(self.player))
        self._step(788)
        self.assertIsNone(self.stage.failure_reason)
        self._step(1)
        self.assertIn("각성한 분신", self.stage.failure_reason)
