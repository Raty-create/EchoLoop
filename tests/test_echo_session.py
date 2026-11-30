"""Exercise echo rewind, movement playback, and hostile awakening."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import CloneState
from entities.player import Player
from systems.echo_session import EchoSession
from systems.motion import LOGIC_FPS


class EchoSessionTests(unittest.TestCase):
    def test_rewind_and_replay_from_the_recording_origin(self):
        player = Player(100, 100, 400, 400)
        echo = EchoSession()
        clear = lambda bounds: False
        step = 1 / LOGIC_FPS
        self.assertTrue(echo.toggle(player, 0, (400, 400), clear))
        player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_RIGHT)
        for _ in range(15):
            previous = player.x, player.y
            player.update(step)
            echo.record(player, previous)
        end = player.x, player.y
        self.assertTrue(echo.toggle(player, 0, (400, 400), clear))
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

    def test_do_not_rewind_into_a_blocked_origin(self):
        player = Player(100, 100, 400, 400)
        echo = EchoSession()
        echo.toggle(player, 0, (400, 400), lambda bounds: False)
        player.move_to(150, 100)
        echo.record(player, (100, 100))
        self.assertFalse(echo.toggle(player, 0, (400, 400), lambda bounds: True))
        self.assertEqual(player.x, 150)
        self.assertIsNone(echo.start)
        self.assertIsNone(echo.clone)
