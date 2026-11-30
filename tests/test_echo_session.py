"""Exercise echo rewind, movement playback, and hostile awakening."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import CloneState
from entities.player import Player
from systems.echo_session import EchoSession
from systems.input_recorder import RecordedPose
from systems.motion import LOGIC_FPS


class EchoSessionTests(unittest.TestCase):
    def test_first_movement_starts_recording_and_replay_rewinds_to_spawn(self):
        player = Player(100, 100, 400, 400)
        echo = EchoSession()
        clear = lambda bounds: False
        step = 1 / LOGIC_FPS
        spawn = RecordedPose(0, 100, 100)
        echo.record(player, spawn, moved=False)
        self.assertFalse(echo.replay_round(player, spawn, (400, 400), clear))
        player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_RIGHT)
        for _ in range(15):
            player.update(step)
            echo.record(player, RecordedPose(0, player.x, player.y), moved=True)
        end = player.x, player.y
        echo.record(player, RecordedPose(0, *end), moved=False)
        self.assertEqual(echo.recorder.frame_count, 16)
        self.assertEqual(echo.recorder.movement_frame_count, 15)
        self.assertTrue(echo.replay_round(player, spawn, (400, 400), clear))
        self.assertEqual(echo.round_number, 2)
        self.assertEqual((player.x, player.y), (100, 100))
        self.assertFalse(player.pressed_keys)
        clone = echo.clone
        self.assertIsNotNone(clone)
        for _ in range(15):
            clone.update(step, player)
        self.assertEqual((clone.x, clone.y), end)
        while clone.remaining_awakening_seconds > 1:
            clone.update(step, player)
        self.assertIs(clone.clone_state, CloneState.WARNING)
        while clone.clone_state is not CloneState.CHASE:
            clone.update(step, player)
        clone.update(step, player)
        self.assertLess(clone.x, end[0])

    def test_replay_keeps_recorded_floor_changes_when_the_player_stays_at_spawn(self):
        player = Player(120, 100, 400, 400)
        echo = EchoSession()
        spawn = RecordedPose(0, 100, 100)
        echo.record(player, RecordedPose(0, 120, 100), moved=True)
        echo.record(player, RecordedPose(1, 150, 200, 12), moved=False)
        self.assertTrue(echo.replay_round(player, spawn, (400, 400), lambda bounds: False))
        echo.clone.update(1 / LOGIC_FPS)
        self.assertEqual(echo.floor, 0)
        echo.clone.update(1 / LOGIC_FPS)
        self.assertEqual(echo.floor, 1)
        self.assertEqual((echo.clone.x, echo.clone.y), (150, 200))
        self.assertEqual(echo.clone.replay_pose.height, 12)
        self.assertEqual((player.x, player.y), (100, 100))
