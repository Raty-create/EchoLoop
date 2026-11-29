"""Input-driven checks for the motion puzzle campaign."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from systems.motion import MotionDevice, MotionNetwork, MotionPattern, MotionStep


class MotionNetworkTests(unittest.TestCase):
    def test_freezing_mid_motion_and_transferring_never_duplicates_a_pattern(self):
        first = MotionPattern("long", (MotionStep(1, 10, 4), MotionStep(0, 5, 2)))
        second = MotionPattern("short", (MotionStep(1, 2, 0),))
        source = MotionDevice(0, first)
        other = MotionDevice(0, second)
        receiver = MotionDevice(0)
        network = MotionNetwork({"source": source, "other": other, "receiver": receiver})
        for _ in range(4):
            source.tick(lambda pose: False)
        self.assertTrue(network.transfer("source"))
        self.assertFalse(network.transfer("other"))
        source.tick(lambda pose: False)
        self.assertEqual(source.pose, 0.4)
        self.assertTrue(network.transfer("receiver"))
        self.assertIs(receiver.pattern, first)
        self.assertIs(other.pattern, second)
        self.assertIsNone(network.carried)
        receiver.tick(lambda pose: pose > 0)
        self.assertEqual(receiver.elapsed, 0)
        for _ in range(14):
            receiver.tick(lambda pose: False)
        self.assertEqual(receiver.pose, 1)
        self.assertEqual(receiver.phase, 1)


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

    def test_stage_one_transfers_motion_and_advances(self):
        main.load_stage(1)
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
        self.assertEqual(main.fade_target, 2)
        self.step(45)
        self.assertEqual(main.stage_number, 2)

    def test_stage_two_lift_waits_for_the_correct_floor_and_reaches_the_exit(self):
        main.load_stage(2)
        main.stage.vision_enabled = False
        stage = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.motion.devices["rail"].pose == 1)
        self.press(pico2d.SDLK_SPACE)
        self.step(100, pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_SPACE)
        self.step(20, pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_f)
        self.assertFalse(stage.in_transit)
        lift = stage.motion.devices["lift"]
        self.wait_for(lambda: lift.pose <= 0.06)
        self.press(pico2d.SDLK_f)
        self.assertTrue(stage.in_transit)
        x = main.player.x
        self.step(10, pico2d.SDLK_RIGHT)
        self.assertEqual(main.player.x, x)
        self.wait_for(lambda: stage.floor == 1)
        self.assertIs(main.stage_map, stage.floors[1])
        self.step(160, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_DOWN)
        self.assertTrue(stage.has_key)
        self.step(20, pico2d.SDLK_UP)
        self.step(10, pico2d.SDLK_RIGHT)
        self.key(pico2d.SDLK_f)
        self.key(pico2d.SDLK_f)
        self.assertEqual(stage.floor, 0)
        self.key(pico2d.SDLK_f, pico2d.SDL_KEYUP)
        self.step(35, pico2d.SDLK_UP)
        self.assertTrue(stage.is_complete)
        self.assertEqual(main.fade_target, 3)
        self.step(45)
        self.assertEqual(main.stage_number, 3)

    def test_restart_restores_all_devices_and_the_start_floor(self):
        main.load_stage(3)
        main.stage.vision_enabled = False
        previous = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: previous.motion.devices["conveyor"].pose == 1)
        self.press(pico2d.SDLK_SPACE)
        self.assertEqual(previous.carried_name, "긴 정지")
        self.press(pico2d.SDLK_r)
        self.assertIsNot(main.stage, previous)
        self.assertEqual(main.stage.floor, 1)
        self.assertIsNone(main.stage.motion.carried)
        self.assertEqual(main.stage.motion.devices["conveyor"].pose, 0)
        self.assertEqual(main.stage.motion.devices["conveyor"].pattern.name, "긴 정지")

    def test_water_rising_on_the_player_restarts_the_cooling_stage(self):
        main.load_stage(3)
        main.stage.vision_enabled = False
        stage = main.stage
        stage.motion.transfer("conveyor")
        stage.motion.transfer("valve")
        stairs = next(portal for portal in stage.portals if portal.floor == 1)
        x, y = stage.tile_map.position_for_tile(stairs.tile)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self.press(pico2d.SDLK_f)
        self.step(20, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.motion.devices["valve"].pose == 1)
        self.step(40, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.failure_reason is not None)
        self.wait_for(lambda: main.stage is not stage)
        self.assertEqual(main.stage.floor, 1)
        self.assertEqual(main.stage.motion.devices["valve"].pose, 0)

    def test_cooling_motion_survives_floor_change_and_unlocks_exit(self):
        main.load_stage(3)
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
        main.load_stage(3)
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
