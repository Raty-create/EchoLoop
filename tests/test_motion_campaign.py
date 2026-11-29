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

    def wait_for(self, condition, frames=500):
        for _ in range(frames):
            if condition():
                return
            self.step(1)
        self.assertTrue(condition())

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

    def test_cooling_motion_survives_floor_change_and_unlocks_exit(self):
        main.load_stage(-1)
        main.stage.vision_enabled = False
        stage = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        conveyor = stage.motion.devices["conveyor"]
        self.wait_for(lambda: conveyor.pose == 1)
        self.press(pico2d.SDLK_SPACE)
        self.step(120, pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_SPACE)
        valve = stage.motion.devices["valve"]
        self.step(30, pico2d.SDLK_RIGHT)
        pose_before = valve.pose
        self.press(pico2d.SDLK_f)
        self.assertEqual(stage.floor, 0)
        self.assertIs(main.stage_map, stage.floors[0])
        self.assertEqual(valve.pose, pose_before)
        self.step(20, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: valve.pose == 1)
        self.step(120, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: valve.pose == 0)
        self.step(60, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_DOWN)
        self.assertTrue(stage.has_key)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(35, pico2d.SDLK_UP)
        self.assertTrue(stage.is_complete)

    def test_short_pattern_crosses_the_narrow_bypass(self):
        main.load_stage(-1)
        main.stage.vision_enabled = False
        stage = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.motion.devices["conveyor"].pose == 1)
        self.press(pico2d.SDLK_SPACE)
        self.step(90, pico2d.SDLK_RIGHT)
        self.step(30, pico2d.SDLK_DOWN)
        self.press(pico2d.SDLK_SPACE)
        self.step(30, pico2d.SDLK_LEFT)
        self.step(10, pico2d.SDLK_UP)
        self.press(pico2d.SDLK_SPACE)
        self.assertEqual(stage.carried_name, "짧은 왕복")
        self.step(60, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_UP)
        self.press(pico2d.SDLK_SPACE)
        self.step(30, pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_f)
        self.step(30, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        valve = stage.motion.devices["valve"]
        self.wait_for(lambda: valve.pose < 0.25)
        self.wait_for(lambda: valve.pose >= 0.82)
        self.step(20, pico2d.SDLK_RIGHT)
        self.assertEqual(main.player.x, stage.tile_map.position_for_tile((8, 3))[0])
        self.assertIsNone(stage.failure_reason)
        self.step(100, pico2d.SDLK_RIGHT)
        self.step(30, pico2d.SDLK_DOWN)
        self.wait_for(lambda: valve.pose > 0.75)
        self.wait_for(lambda: valve.pose <= 0.22)
        self.step(60, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_DOWN)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(35, pico2d.SDLK_UP)
        self.assertTrue(stage.is_complete)
