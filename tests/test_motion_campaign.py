"""Input-driven checks for the motion puzzle campaign."""

import sys
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from entities.player import PlayerState
from stage_guidance import current_objective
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


class MotionLayoutTests(unittest.TestCase):
    def test_each_echo_latch_partitions_the_route_to_the_key(self):
        routes = ((1, 0, (13, 4), (21, 7)), (2, 0, (6, 6), (19, 1)), (3, 1, (6, 6), (21, 6)))
        for number, floor, start, key in routes:
            with self.subTest(stage=number):
                stage = main.build_stage(number)
                tile_map = stage.floors[floor]
                latch = next(p for p in stage._passages if p.floor == floor and p.echo_plate is not None)
                self.assertFalse(self._reachable(tile_map, start, key, latch.bounds))
                self.assertTrue(self._reachable(tile_map, start, key, None))

    @staticmethod
    def _reachable(tile_map, start, goal, barrier):
        pending = deque([start])
        visited = {start}
        while pending:
            column, row = pending.popleft()
            if (column, row) == goal:
                return True
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                tile = column + dx, row + dy
                if tile in visited or tile_map.is_wall_at(tile[0], tile_map.height - 1 - tile[1]):
                    continue
                x, y = tile_map.position_for_tile(tile)
                if barrier is not None and barrier[0] <= x < barrier[1] and barrier[2] <= y < barrier[3]:
                    continue
                visited.add(tile)
                pending.append(tile)
        return False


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

    def finish_device_work(self):
        work = main.stage.device_work
        self.assertIsNotNone(work)
        if work.control.task_id == "pump":
            self.press(pico2d.SDLK_SPACE)
            self.assertEqual(work.job.progress, 0)
            self.step(72)
            for pulse in range(3):
                if pulse:
                    self.step(108)
                self.press(pico2d.SDLK_SPACE)
                if pulse == 0:
                    self.press(pico2d.SDLK_SPACE)
                    self.assertEqual(work.job.progress, 1)
        else:
            # The letters are the actual keypad presses, including each confirmation.
            solutions = {
                "inspection": "rrcrrrcrrc",
                "shutter": "urdruc",
                "archive": "uruuc",
                "lift": "llc",
                "cold_inspection": "lclllclcllc",
                "socket": "uurdruuc",
                "valve": "uurdc",
            }
            keys = dict(l=pico2d.SDLK_LEFT, r=pico2d.SDLK_RIGHT, u=pico2d.SDLK_UP,
                        d=pico2d.SDLK_DOWN, c=pico2d.SDLK_SPACE)
            for action in solutions[work.control.task_id]:
                self.press(keys[action])
        self.assertTrue(work.job.complete)
        self.assertIsNone(main.stage.device_work)

    def operate_device(self):
        self.press(pico2d.SDLK_f)
        self.finish_device_work()

    def next_echo_round(self):
        self.key(pico2d.SDLK_SPACE)
        self.press(pico2d.SDLK_RETURN)
        self.key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)

    def open_echo_bridge(self, stage):
        bridge = next(p for p in stage.passages if p.kind == "bridge")
        self.assertFalse(stage.passage_open(bridge))
        self.step(10, pico2d.SDLK_DOWN)
        self.next_echo_round()
        self.assertEqual((main.player.x, main.player.y), stage.tile_map.player_start_position())
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.passage_open(bridge))

    def test_round_records_from_first_step_and_requires_both_keys(self):
        main.load_stage(1)
        stage = main.stage
        stage.vision_enabled = False
        self.step(30)
        self.next_echo_round()
        self.assertEqual(stage.echo.recorder.frame_count, 0)
        self.assertEqual(stage.echo.round_number, 1)
        self.step(4, pico2d.SDLK_RIGHT)
        self.step(8)
        self.assertEqual(stage.echo.recorder.frame_count, 12)
        self.assertEqual(stage.echo.recorder.movement_frame_count, 4)
        self.press(pico2d.SDLK_RETURN)
        self.press(pico2d.SDLK_SPACE)
        self.assertIsNone(stage.echo.clone)
        pose = stage.motion.devices["source"].pose
        destination = main.player.x, main.player.y
        self.next_echo_round()
        self.assertEqual(stage.echo.round_number, 2)
        self.assertEqual((main.player.x, main.player.y), stage.tile_map.player_start_position())
        self.assertEqual(stage.motion.devices["source"].pose, pose)
        self.step(12)
        self.assertEqual((stage.echo.clone.x, stage.echo.clone.y), destination)
        self.assertEqual(stage.echo.recorder.frame_count, 0)

    def walk_around_device(self, frames_right):
        self.step(6, pico2d.SDLK_UP)
        self.step(frames_right, pico2d.SDLK_RIGHT)
        self.step(6, pico2d.SDLK_DOWN)

    def wait_for(self, condition, frames=500):
        for _ in range(frames):
            if condition():
                return
            self.step(1)
        self.assertTrue(condition())

    def test_device_bases_block_walking_and_leave_room_to_interact(self):
        for number in (1, 2, 3):
            main.load_stage(number)
            stage = main.stage
            stage.vision_enabled = False
            for control in stage.controls:
                with self.subTest(stage=number, device=control.name):
                    x, y = stage.tile_map.position_for_tile(control.tile)
                    main.player.move_to(x, y - stage.tile_map.tile_size - main.player.SPRITE_FOOT_OFFSET)
                    self.step(20, pico2d.SDLK_UP)
                    _, _, base_front, _ = control.bounds
                    foot_top = main.player.collision_bounds[3]
                    self.assertEqual(foot_top, base_front)
                    self.assertFalse(main.intersects_solid(main.player.collision_bounds))
                    self.assertIs(stage.nearby_control(main.player), control)
                    pattern = stage.motion.devices[control.device_id].pattern
                    self.assertEqual(stage.control_prompt(main.player), (control, pattern is not None))

    def test_stage_one_transfers_motion_and_advances(self):
        main.load_stage(1)
        stage = main.stage
        stage.vision_enabled = False
        self.assertIsNone(stage.control_prompt(main.player))
        first_goal = current_objective(1, stage, main.player)
        self.assertIn("이송기", first_goal.title)
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(70)
        source = main.stage.motion.devices["source"]
        self.assertEqual(source.pose, 1)
        pattern = source.pattern
        self.press(pico2d.SDLK_SPACE)
        self.assertIs(source.pattern, pattern)
        self.key(pico2d.SDLK_f)
        work = main.stage.device_work
        self.assertIsNotNone(work)
        self.assertFalse(work.warning)
        self.assertIn("맞닿은 채 멈추고", work.outcome)
        self.assertIs(source.pattern, pattern)
        self.key(pico2d.SDLK_f)
        self.assertIs(main.stage.device_work, work)
        self.key(pico2d.SDLK_f, pico2d.SDL_KEYUP)
        self.finish_device_work()
        self.assertIs(main.stage.motion.carried, pattern)
        self.assertIsNone(source.pattern)
        self.assertIn("발판을 건너세요", current_objective(1, stage, main.player).title)
        self.walk_around_device(20)
        self.step(58, pico2d.SDLK_RIGHT)
        self.assertEqual(source.pose, 1)
        prompt = main.stage.control_prompt(main.player)
        self.assertEqual(prompt[0].device_id, "gate")
        self.assertTrue(prompt[1])
        self.assertIn("셔터에 움직임", current_objective(1, stage, main.player).title)
        self.operate_device()
        self.assertIs(main.stage.motion.devices["gate"].pattern, pattern)
        self.assertIsNone(main.stage.motion.carried)
        self.step(70)
        gate = next(p for p in stage.passages if p.kind == "shutter")
        self.assertTrue(gate.is_open(stage.motion.devices["gate"].pose))
        self.assertTrue(stage.intersects_solid(gate.bounds))
        self.walk_around_device(20)
        self.step(20, pico2d.SDLK_DOWN)
        self.step(11, pico2d.SDLK_LEFT)
        self.next_echo_round()
        self.assertEqual((main.player.x, main.player.y), stage.tile_map.player_start_position())
        self.assertIs(stage.motion.devices["gate"].pattern, pattern)
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.walk_around_device(20)
        self.step(58, pico2d.SDLK_RIGHT)
        self.walk_around_device(20)
        self.wait_for(lambda: stage.passage_open(gate))
        self.assertTrue(stage.passage_open(gate))
        self.step(49, pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_BACKSPACE)
        self.step(30, pico2d.SDLK_DOWN)
        self.step(20, pico2d.SDLK_RIGHT)
        self.assertTrue(main.stage.has_key)
        self.assertIn("출구", current_objective(1, stage, main.player).title)
        self.step(25, pico2d.SDLK_UP)
        self.assertTrue(main.stage.is_complete)
        self.assertEqual(main.fade_target, 2)
        self.step(45)
        self.assertEqual(main.stage_number, 2)

    def test_open_task_pauses_motion_and_escape_cancels_without_a_transfer(self):
        main.load_stage(1)
        stage = main.stage
        stage.vision_enabled = False
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        source = stage.motion.devices["source"]
        pattern, elapsed = source.pattern, source.elapsed
        self.key(pico2d.SDLK_RIGHT)
        self.press(pico2d.SDLK_f)
        self.assertIsNotNone(stage.device_work)
        self.assertTrue(stage.device_work.warning)
        self.assertIn("길이 막힌", stage.device_work.outcome)
        self.assertFalse(main.player.pressed_keys)
        self.press(pico2d.SDLK_SPACE)
        self.assertIsNotNone(stage.device_work)
        self.step(110)
        self.assertEqual(source.elapsed, elapsed)
        self.assertIs(source.pattern, pattern)
        self.press(pico2d.SDLK_ESCAPE)
        self.assertIsNone(stage.device_work)
        self.assertIsNone(stage.motion.carried)
        self.step(1)
        self.assertNotEqual(source.elapsed, elapsed)
        self.key(pico2d.SDLK_RIGHT, pico2d.SDL_KEYUP)
        self.operate_device()
        self.assertIn("다시 연결", current_objective(1, stage, main.player).title)
        self.operate_device()
        self.assertIs(source.pattern, pattern)

    def test_echo_alone_cannot_open_unpowered_shutter_and_awakens(self):
        main.load_stage(1)
        stage = main.stage
        stage.vision_enabled = False
        gate = next(p for p in stage.passages if p.kind == "shutter")
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(70)
        self.operate_device()
        self.walk_around_device(20)
        self.step(58, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_DOWN)
        self.step(7, pico2d.SDLK_RIGHT)
        self.next_echo_round()
        self.step(1, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.walk_around_device(20)
        self.step(58, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_DOWN)
        self.step(7, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.echo_on_plate(gate))
        self.assertIsNone(stage.motion.devices["gate"].pattern)
        self.assertTrue(stage.intersects_solid(gate.bounds))
        self.wait_for(lambda: stage.restart_ready or stage.failure_reason is not None, frames=920)
        self.assertIn("각성한 분신", stage.failure_reason)
        self.wait_for(lambda: main.stage is not stage)
        self.assertIsNone(main.stage.echo.clone)

    def start_lift(self):
        main.load_stage(2)
        main.stage.vision_enabled = False
        stage = main.stage
        lift = stage.motion.devices["lift"]
        self.assertEqual(lift.pose, 1)
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.motion.devices["rail"].pose == 1)
        self.operate_device()
        self.open_echo_bridge(stage)
        self.walk_around_device(20)
        self.step(82, pico2d.SDLK_RIGHT)
        self.operate_device()
        self.step(1)
        self.assertLess(lift.pose, 1)
        self.walk_around_device(28)
        self.step(40, pico2d.SDLK_UP)
        self.press(pico2d.SDLK_f)
        self.assertFalse(stage.in_transit)
        self.assertTrue(main.intersects_solid(stage.tile_map.bounds_for_tile(stage.shaft.docks[0].tile)))
        self.wait_for(lambda: lift.pose == 0)
        return stage, lift

    def test_stage_two_lift_waits_for_the_correct_floor_and_reaches_the_exit(self):
        stage, lift = self.start_lift()
        self.assertEqual(stage.visible_lift_room(), (0, 1.0))
        self.assertEqual(stage.shaft.docks[0].tile[0], stage.shaft.docks[1].tile[0])
        self.step(10, pico2d.SDLK_UP)
        self.assertTrue(stage.on_lift(main.player))
        self.assertFalse(stage.in_transit)
        self.step(60)
        self.assertEqual(lift.pose, 0)
        ground_x, ground_y = stage.scene_player_position(main.player)
        self.wait_for(lambda: lift.pose >= 0.5)
        self.assertTrue(stage.in_transit)
        self.assertEqual(stage.lift_platform_alpha(main.player), 255)
        self.assertGreater(stage.scene_player_position(main.player)[1], ground_y)
        self.assertEqual(stage.scene_player_position(main.player)[0], ground_x)
        self.assertEqual(stage.floor, 0)
        self.assertIsNone(main.fade_remaining)
        self.assertIsNone(stage.visible_lift_room())
        self.wait_for(lambda: lift.pose >= 0.99)
        self.assertEqual(stage.visible_lift_room()[0], 1)
        self.assertLess(stage.visible_lift_room()[1], 1)
        last_y = main.camera.y
        self.wait_for(lambda: stage.floor == 1)
        self.assertIs(main.stage_map, stage.floors[1])
        self.assertEqual(stage.visible_lift_room(), (1, 1.0))
        self.assertLess(abs(main.camera.y - last_y), 4)
        column, row = stage.shaft.docks[1].tile
        tile_map = main.stage_map
        self.assertEqual(row, tile_map.height - 1)
        self.assertEqual(tile_map.rows[row][column], tile_map.LIFT_OPENING)
        self.assertEqual(tile_map.rows[row - 1][column], tile_map.FLOOR)
        self.assertEqual(tile_map.rows[row][column - 1], tile_map.WALL)
        self.assertEqual(tile_map.rows[row][column + 1], tile_map.WALL)
        self.assertEqual(stage.scene_player_position(main.player)[1] + main.player.SPRITE_FOOT_OFFSET,
                         stage.shaft.top[1])
        self.step(70, pico2d.SDLK_UP)
        self.step(160, pico2d.SDLK_LEFT)
        self.step(20, pico2d.SDLK_DOWN)
        self.assertTrue(stage.has_key)
        self.step(20, pico2d.SDLK_UP)
        self.step(10, pico2d.SDLK_LEFT)
        self.assertTrue(stage.on_stairs)
        self.assertEqual(stage.floor, 1)
        self.wait_for(lambda: not stage.on_stairs)
        self.assertEqual(stage.floor, 0)
        self.assertEqual(stage.echo.floor, 0)
        self.step(25, pico2d.SDLK_UP)
        self.assertTrue(stage.is_complete)
        self.assertEqual(main.fade_target, 3)
        self.step(45)
        self.assertEqual(main.stage_number, 3)

    def test_lift_carries_the_player_down_without_a_cut(self):
        stage, lift = self.start_lift()
        self.press(pico2d.SDLK_f)
        self.assertTrue(stage.in_transit)
        self.wait_for(lambda: stage.floor == 1)
        self.assertFalse(stage.in_transit)
        self.step(10, pico2d.SDLK_UP)
        self.assertFalse(stage.on_lift(main.player))
        self.press(pico2d.SDLK_f)
        start = stage.scene_player_position(main.player)
        self.step(60)
        self.assertEqual(lift.pose, 1)
        self.wait_for(lambda: lift.pose <= 0.5)
        self.assertTrue(stage.in_transit)
        self.assertEqual(stage.floor, 1)
        self.assertLess(stage.scene_player_position(main.player)[1], start[1])
        self.assertIsNone(main.fade_remaining)
        self.assertIsNone(stage.visible_lift_room())
        upper_landing = stage.tile_map.bounds_for_tile(stage.shaft.docks[1].tile)
        self.assertTrue(main.intersects_solid(upper_landing))
        self.wait_for(lambda: stage.floor == 0)
        self.assertFalse(stage.in_transit)
        self.assertTrue(stage.on_lift(main.player))
        self.assertEqual(lift.pose, 0)

    def test_lift_holds_the_landing_while_the_player_is_at_the_edge(self):
        stage, lift = self.start_lift()
        self.step(6, pico2d.SDLK_UP)
        self.assertFalse(stage.on_lift(main.player))
        self.step(160)
        self.assertEqual(lift.pose, 0)
        self.step(4, pico2d.SDLK_UP)
        self.assertTrue(stage.in_transit)
        self.wait_for(lambda: stage.floor == 1)
        self.assertFalse(main.intersects_solid(main.player.collision_bounds))

    def test_empty_lift_fades_by_the_observers_floor_in_both_directions(self):
        stage, lift = self.start_lift()
        alpha = lambda: stage.lift_platform_alpha(main.player)
        self.assertEqual(alpha(), 255)
        self.wait_for(lambda: lift.pose >= 0.25)
        self.assertTrue(0 < alpha() < 255)
        self.wait_for(lambda: lift.pose >= 0.5)
        self.assertEqual(alpha(), 0)
        self.wait_for(lambda: lift.phase == 1 and lift.pose <= 0.75)
        self.assertEqual(alpha(), 0)
        self.wait_for(lambda: lift.pose <= 0.25)
        self.assertTrue(0 < alpha() < 255)
        self.wait_for(lambda: lift.pose == 0)
        self.assertEqual(alpha(), 255)

        self.press(pico2d.SDLK_f)
        self.wait_for(lambda: stage.floor == 1)
        self.step(10, pico2d.SDLK_UP)
        self.assertFalse(stage.on_lift(main.player))
        self.assertEqual(alpha(), 255)
        self.wait_for(lambda: lift.pose <= 0.75)
        self.assertTrue(0 < alpha() < 255)
        self.wait_for(lambda: lift.pose <= 0.5)
        self.assertEqual(alpha(), 0)
        self.wait_for(lambda: lift.phase == 0 and lift.pose >= 0.25)
        self.assertEqual(alpha(), 0)
        self.wait_for(lambda: lift.pose >= 0.75)
        self.assertTrue(0 < alpha() < 255)
        self.wait_for(lambda: lift.pose == 1)
        self.assertEqual(alpha(), 255)

    def test_restart_restores_all_devices_and_the_start_floor(self):
        main.load_stage(3)
        main.stage.vision_enabled = False
        previous = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: previous.motion.devices["conveyor"].pose == 1)
        self.operate_device()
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
        stairs = next(portal for portal in stage.portals if portal.floor == 1)
        x, y = stage.tile_map.position_for_tile(stairs.stair_exit)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self.step(10, pico2d.SDLK_RIGHT)
        self.assertTrue(stage.on_stairs)
        self.wait_for(lambda: not stage.on_stairs)
        self.assertEqual(stage.floor, 0)
        for tile in ((5, 8), (13, 9), (23, 8)):
            x, y = stage.tile_map.position_for_tile(tile)
            bounds = main.player._collision_bounds(x, y - main.player.SPRITE_FOOT_OFFSET)
            self.assertFalse(stage.tile_map.intersects_solid(bounds))
            self.assertTrue(stage.intersects_solid(bounds))

        self.step(20, pico2d.SDLK_DOWN)
        self.assertIsNone(stage.failure_reason)
        self.assertEqual(main.player.collision_bounds[2], stage.tile_map.bounds_for_tile((5, 6))[2])
        stage.motion.transfer("conveyor")
        stage.motion.transfer("valve")
        self.wait_for(lambda: stage.motion.devices["valve"].pose >= stage.flood.dry_pose)
        self.step(20, pico2d.SDLK_DOWN)
        self.assertIsNone(stage.failure_reason)
        self.assertEqual(stage.player_draw_height(main.player), 0)
        self.wait_for(lambda: stage.failure_reason is not None)
        self.wait_for(lambda: main.stage is not stage)
        self.assertEqual(main.stage.floor, 1)
        self.assertEqual(main.stage.motion.devices["valve"].pose, 0)

    def collect_cooling_key_and_exit(self, stage, valve):
        self.step(10, pico2d.SDLK_DOWN)
        self.wait_for(lambda: valve.pose < stage.flood.dry_pose)
        self.wait_for(lambda: valve.pose >= stage.flood.dry_pose)
        self.step(10, pico2d.SDLK_DOWN)
        self.assertTrue(stage.has_key)
        self.step(20, pico2d.SDLK_UP)
        self.step(20, pico2d.SDLK_RIGHT)
        self.step(35, pico2d.SDLK_UP)
        self.assertTrue(stage.is_complete)

    def cross_cooling_float(self, stage, valve):
        floating = next(p for p in stage.passages if p.kind == "float")
        self.wait_for(lambda: valve.pose > 0.75)
        self.wait_for(lambda: stage.passage_open(floating))
        self.step(60, pico2d.SDLK_RIGHT)
        self.assertGreater(main.player.x, floating.bounds[1])
        self.press(pico2d.SDLK_BACKSPACE)

    def test_cooling_motion_survives_floor_change_and_unlocks_exit(self):
        main.load_stage(3)
        main.stage.vision_enabled = False
        stage = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        conveyor = stage.motion.devices["conveyor"]
        self.wait_for(lambda: conveyor.pose == 1)
        self.operate_device()
        self.open_echo_bridge(stage)
        self.walk_around_device(20)
        self.step(110, pico2d.SDLK_RIGHT)
        self.operate_device()
        valve = stage.motion.devices["valve"]
        pattern = valve.pattern
        self.walk_around_device(20)
        self.step(17, pico2d.SDLK_RIGHT)
        self.assertTrue(stage.on_stairs)
        self.wait_for(lambda: not stage.on_stairs)
        self.assertEqual(stage.floor, 0)
        self.assertIs(main.stage_map, stage.floors[0])
        self.assertIs(valve.pattern, pattern)
        self.assertEqual({frame.pose.floor for frame in stage.echo.recorder.frames}, {0, 1})
        self.step(10, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: valve.pose == 1)
        self.step(120, pico2d.SDLK_RIGHT)
        self.cross_cooling_float(stage, valve)
        self.collect_cooling_key_and_exit(stage, valve)

    def test_short_pattern_crosses_the_narrow_bypass(self):
        main.load_stage(3)
        main.stage.vision_enabled = False
        stage = main.stage
        self.step(1, pico2d.SDLK_UP)
        self.step(30, pico2d.SDLK_RIGHT)
        self.wait_for(lambda: stage.motion.devices["conveyor"].pose == 1)
        self.operate_device()
        self.open_echo_bridge(stage)
        self.walk_around_device(20)
        self.step(79, pico2d.SDLK_RIGHT)
        self.step(30, pico2d.SDLK_DOWN)
        self.operate_device()
        self.step(30, pico2d.SDLK_LEFT)
        self.step(10, pico2d.SDLK_UP)
        self.operate_device()
        self.assertEqual(stage.carried_name, "짧은 왕복")
        self.step(60, pico2d.SDLK_RIGHT)
        self.step(20, pico2d.SDLK_UP)
        self.operate_device()
        self.step(30, pico2d.SDLK_RIGHT)
        self.step(5, pico2d.SDLK_UP)
        self.assertTrue(stage.on_stairs)
        self.wait_for(lambda: not stage.on_stairs)
        self.step(30, pico2d.SDLK_UP)
        self.step(10, pico2d.SDLK_RIGHT)
        valve = stage.motion.devices["valve"]
        self.wait_for(lambda: valve.pose < 0.25)
        self.wait_for(lambda: valve.pose >= 0.82)
        self.step(20, pico2d.SDLK_RIGHT)
        self.assertEqual(main.player.x, stage.tile_map.position_for_tile((8, 3))[0])
        self.assertIsNone(stage.failure_reason)
        self.step(50, pico2d.SDLK_RIGHT)
        self.step(30, pico2d.SDLK_DOWN)
        self.step(50, pico2d.SDLK_RIGHT)
        self.cross_cooling_float(stage, valve)
        self.collect_cooling_key_and_exit(stage, valve)

    def test_stairs_animate_both_sides_and_exit_at_the_authored_tile(self):
        main.load_stage(3)
        stage = main.stage
        stage.vision_enabled = False
        entrance = next(portal for portal in stage.portals if portal.floor == 1)
        left, _, _, _ = stage.tile_map.bounds_for_tile(entrance.tile)
        _, y = stage.tile_map.position_for_tile(entrance.tile)
        ground_y = y - main.player.SPRITE_FOOT_OFFSET
        main.player.move_to(left - 0.25, ground_y)
        self.assertNotIn("F", stage.control_hint(main.player))
        self.press(pico2d.SDLK_f)
        self.step(1)
        self.assertFalse(stage.on_stairs)

        main.player.move_to(left, ground_y)
        self.step(1)
        self.assertTrue(stage.on_stairs)
        self.assertEqual(stage.floor, 1)
        self.step(5)
        self.assertEqual(main.player.state, PlayerState.MOVE)
        self.assertLess(stage.stair_player_height(main.player), 0)
        self.wait_for(lambda: stage.floor == 0)
        self.assertEqual(stage.stairs_fade, 1.0)
        self.step(8)
        self.assertTrue(stage.on_stairs)
        self.assertEqual(main.player.state, PlayerState.MOVE)
        self.assertGreater(stage.stair_player_height(main.player), 0)
        self.wait_for(lambda: not stage.on_stairs)
        x, y = stage.tile_map.position_for_tile((5, 6))
        self.assertEqual((main.player.x, main.player.y + main.player.SPRITE_FOOT_OFFSET), (x, y))
        self.step(10, pico2d.SDLK_LEFT)
        self.assertTrue(stage.on_stairs)
        self.step(5)
        self.assertEqual(stage.floor, 0)
        self.assertEqual(main.player.state, PlayerState.MOVE)
        self.wait_for(lambda: not stage.on_stairs)
        self.assertEqual(stage.floor, 1)
        x, y = stage.tile_map.position_for_tile((21, 6))
        self.assertEqual((main.player.x, main.player.y + main.player.SPRITE_FOOT_OFFSET), (x, y))
        self.step(20)
        self.assertFalse(stage.on_stairs)
