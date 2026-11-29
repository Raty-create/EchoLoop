"""Input-driven checks for the motion puzzle campaign."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main


class MotionCampaignTests(unittest.TestCase):
    def key(self, key, type=pico2d.SDL_KEYDOWN):
        with patch.object(pico2d, "get_events", return_value=[SimpleNamespace(type=type, key=key)]):
            self.assertTrue(main.handle_events())

    def step(self, frames, key=None):
        if key is not None:
            self.key(key)
        for _ in range(frames):
            main.update(1 / 60)
        if key is not None:
            self.key(key, pico2d.SDL_KEYUP)

    def press(self, key):
        self.key(key)
        self.key(key, pico2d.SDL_KEYUP)

    def test_workbench_transfers_and_restarts(self):
        main.load_stage(0)
        main.stage.vision_enabled = False
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(70)
        source = main.stage.motion.devices["source"]
        self.assertEqual(source.pose, 1)
        pattern = source.pattern
        self.key(pico2d.SDLK_SPACE)
        self.key(pico2d.SDLK_SPACE)
        self.key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self.assertIs(main.stage.motion.carried, pattern)
        self.assertIsNone(source.pattern)
        self.step(70, pico2d.SDLK_RIGHT)
        self.assertEqual(source.pose, 1)
        self.press(pico2d.SDLK_SPACE)
        self.assertIs(main.stage.motion.devices["gate"].pattern, pattern)
        self.assertIsNone(main.stage.motion.carried)
        self.step(70)
        self.step(60, pico2d.SDLK_RIGHT)
        self.step(30, pico2d.SDLK_DOWN)
        self.step(20, pico2d.SDLK_RIGHT)
        self.assertTrue(main.stage.has_key)
        self.step(25, pico2d.SDLK_UP)
        self.assertTrue(main.stage.is_complete)
        self.press(pico2d.SDLK_r)
        self.assertFalse(main.stage.is_complete)
        self.assertIsNone(main.stage.motion.carried)
        self.assertEqual(main.stage.motion.devices["source"].pose, 0)
