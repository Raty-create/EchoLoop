import sys
import unittest
from pathlib import Path

import pico2d

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.clone import Clone, CloneState
from entities.player import Player
from stages.stage4 import Stage4
from stages.tile_map import TileMap
from systems.input_recorder import InputFrame, Recording


class Stage4Tests(unittest.TestCase):
    def setUp(self) -> None:
        path = Path(__file__).parent / "fixtures" / "stage4_map.txt"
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

    def test_diamond_plate_opens_the_wall_only_while_held(self) -> None:
        tile = self.stage.switch_positions[0]
        x, y = self.stage.tile_map.position_for_tile(tile)
        self.player.is_interacting = True
        self.stage.update(self.player)
        self.assertNotIn(tile, self.stage.active_switches)
        self.player.move_to(x, y - self.player.SPRITE_FOOT_OFFSET)
        for _ in range(20):
            self.stage.update(self.player)
        self.assertIn(tile, self.stage.active_switches)
        self.assertTrue(self.stage.wall.is_open)

        self.player.is_interacting = False
        for _ in range(20):
            self.stage.update(self.player)
        self.assertNotIn(tile, self.stage.active_switches)
        self.assertEqual(self.stage.wall.open_fraction, 0)

        self.player.is_interacting = True
        for _ in range(20):
            self.stage.update(self.player)
        self.assertTrue(self.stage.wall.is_open)
        self.player.move_to(*self.spawn)
        for _ in range(20):
            self.stage.update(self.player)
        self.assertNotIn(tile, self.stage.active_switches)
        self.assertEqual(self.stage.wall.open_fraction, 0)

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
        self._walk(3, pico2d.SDLK_DOWN)
        self._walk(11, pico2d.SDLK_RIGHT)
        self._walk(8, pico2d.SDLK_UP)
        self.assertTrue(self.stage.is_complete)

    def test_awakening_keeps_the_pressure_door_open_until_the_next_recording(self) -> None:
        tile = self.stage.switch_positions[-1]
        x, y = self.stage.tile_map.position_for_tile(tile)
        recording = Recording((InputFrame(frozenset(), True),))
        clone = Clone(recording, x, y - Clone.SPRITE_FOOT_OFFSET, 1120, 680, self.stage.intersects_solid)
        clone._elapsed_frames = clone._awakening_frame - 1
        self.stage.clones.append(clone)
        self._walk(1)
        self.assertIs(clone.clone_state, CloneState.CHASE)
        self.assertNotIn(tile, self.stage.active_switches)
        self.assertTrue(self.stage.door_open)
        self.assertFalse(self.stage.wall.is_open)
        self._save_switch_recording()
        self._walk(20)
        self.assertFalse(self.stage.door_open)

    def test_awakening_keeps_the_diamond_plate_wall_open(self) -> None:
        tile = self.stage.switch_positions[0]
        x, y = self.stage.tile_map.position_for_tile(tile)
        recording = Recording((InputFrame(frozenset(), True),))
        clone = Clone(recording, x, y - Clone.SPRITE_FOOT_OFFSET, 1120, 680, self.stage.intersects_solid)
        clone._elapsed_frames = clone._awakening_frame - 21
        self.stage.clones.append(clone)
        self._walk(20)
        self.assertTrue(self.stage.wall.is_open)

        self._walk(1)
        self.assertIs(clone.clone_state, CloneState.CHASE)
        self._walk(20)
        self.assertFalse(clone.overlaps(self.stage.tile_map.interaction_bounds(tile)))
        self.assertNotIn(tile, self.stage.active_switches)
        self.assertTrue(self.stage.wall.is_open)

class Stage4TrapTests(unittest.TestCase):
    def setUp(self) -> None:
        path = Path(__file__).parent / "fixtures" / "stage4_map.txt"
        rows = path.read_text(encoding="utf-8").splitlines()
        rows[8] = rows[8][:6] + "T" + rows[8][7:]
        tile_map = TileMap(rows, 40)
        self.stage = Stage4(tile_map)
        self.trap = self.stage.traps[0]
        self.spawn = tile_map.player_start_position()
        self.player = Player(*self.spawn, 1120, 680, self.stage.intersects_solid)

    def test_maps_without_spikes_have_no_traps(self) -> None:
        path = Path(__file__).parent / "fixtures" / "stage4_map.txt"
        self.assertEqual(Stage4(TileMap.from_file(path, 40)).traps, ())

    def test_spikes_kill_the_player(self) -> None:
        self.assertEqual(len(self.stage.traps), 1)
        for _ in range(40):
            self.player.apply_input(frozenset((pico2d.SDLK_RIGHT,)), False, 1 / 60)
            self.stage.update(self.player)
        self.assertIn("가시 함정", self.stage.failure_reason)
        self.assertLess(self.player.x, self.trap.x)

    def test_spikes_kill_an_echo_and_free_its_recording_slot(self) -> None:
        self.stage.record_frame(frozenset(), False, False)
        self.assertTrue(self.stage.finish_recording(self.player))
        clone = self.stage.clones[0]
        self.assertEqual(clone._navigation.hazards, (self.trap.bounds,))
        clone.move_to(self.trap.x, self.trap.y - clone.SPRITE_FOOT_OFFSET)
        self.stage.update(self.player)
        self.assertIs(clone.clone_state, CloneState.DEAD)
        self.assertEqual(self.stage.clones, [])
        self.assertIsNone(self.stage.failure_reason)
        self.assertTrue(self.stage.can_record)
