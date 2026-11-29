import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from perspective import PerspectiveView
from title_screen import TitleScreen
from world_layer import WorldLayer



from stages.motion_stage import MotionStage


class GameFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        main.load_stage(1)

    def test_render_deadlines_follow_logic_ticks_across_a_late_frame(self) -> None:
        tick = 1 / main.LOGIC_FPS
        now = 0.0
        presented = []

        def advance_clock(seconds):
            nonlocal now
            now += seconds

        def draw():
            presented.append(update.call_count)
            advance_clock(2.25 * tick if len(presented) == 2 else tick / 4)

        clock = SimpleNamespace(perf_counter=lambda: now, sleep=advance_clock)
        with (
            patch.object(main, "time", clock),
            patch.object(main, "open_fullscreen_canvas", return_value=(800, 600)),
            patch.object(main.pico2d, "close_canvas"),
            patch.object(main, "handle_events", side_effect=lambda: len(presented) < 4),
            patch.object(main, "update") as update,
            patch.object(main, "render", side_effect=draw),
        ):
            main.run()
        self.assertEqual(presented, [1, 2, 4, 5])
        self.assertTrue(all(call.args == (tick,) for call in update.call_args_list))

    def test_enter_fades_from_the_title_into_a_fresh_stage(self) -> None:
        self.addCleanup(main.load_stage, 1)
        main.load_stage(2)
        main.title_screen = TitleScreen()
        title = main.title_screen
        original_player = main.player

        self._step(15, pico2d.SDLK_RIGHT)
        self.assertAlmostEqual(title.elapsed, 0.25)
        self.assertIs(main.player, original_player)
        self.assertFalse(main.player.pressed_keys)
        self._key(pico2d.SDLK_c)
        self._key(pico2d.SDLK_b)
        self.assertIsNone(main.fade_target)

        events = [
            SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_RETURN),
            SimpleNamespace(type=pico2d.SDL_MOUSEMOTION),
        ]
        with patch.object(pico2d, "get_events", return_value=events):
            self.assertTrue(main.handle_events())
        self.assertIs(main.title_screen, title)
        self.assertEqual(main.stage_number, 2)
        self._step(20)
        self.assertIs(main.title_screen, title)
        self.assertIs(main.player, original_player)
        self._step(1)
        self.assertIsNone(main.title_screen)
        self.assertEqual(main.stage_number, 1)
        self.assertEqual(main.fade_remaining, main.STAGE_FADE_IN_SECONDS)
        start_x = main.player.x
        self._step(23, pico2d.SDLK_RIGHT)
        self.assertEqual(main.player.x, start_x)
        self.assertIsNotNone(main.fade_remaining)
        self._step(1)
        self.assertIsNone(main.fade_remaining)
        self._step(2, pico2d.SDLK_RIGHT)
        self.assertGreater(main.player.x, start_x)
        self.assertAlmostEqual(title.elapsed, 0.60)

    def _key(self, key: int, event_type: int = pico2d.SDL_KEYDOWN) -> None:
        event = SimpleNamespace(type=event_type, key=key)
        with patch.object(pico2d, "get_events", return_value=[event]):
            self.assertTrue(main.handle_events())

    def _step(self, frames: int, key: int | None = None) -> None:
        if key is not None:
            self._key(key)
        for _ in range(frames):
            main.update(1 / 60)
            if main.stage.is_complete:
                break
        if key is not None:
            self._key(key, pico2d.SDL_KEYUP)

    def _verify_stage_transition(self, next_stage: int) -> None:
        outgoing_stage = main.stage
        self.assertEqual(main.fade_target, next_stage)

        self._key(pico2d.SDLK_r)
        for _ in range(20):
            main.update(1 / 60)
        self.assertIs(main.stage, outgoing_stage)

        main.update(1 / 60)
        self.assertEqual(main.stage_number, next_stage)
        self.assertEqual(main.fade_remaining, main.STAGE_FADE_IN_SECONDS)
        starting_x = main.player.x
        self._step(23, pico2d.SDLK_RIGHT)
        self.assertEqual(main.player.x, starting_x)
        self.assertIsNotNone(main.fade_remaining)
        main.update(1 / 60)
        self.assertIsNone(main.fade_remaining)

    def test_world_layer_uses_camera_side_to_order_objects_on_the_same_row(self) -> None:
        for eye in (0, 120):
            with self.subTest(eye=eye):
                layer = WorldLayer()
                order = []
                layer.add(100, order.append, "prop", lateral_depth=abs(40 - eye))
                layer.add(100, order.append, "wall", lateral_depth=abs(80 - eye))
                layer.add(80, order.append, "foreground", lateral_depth=900)
                expected = ["wall", "prop"] if eye == 0 else ["prop", "wall"]
                layer.draw()
                self.assertEqual(order, [*expected, "foreground"])

    def test_exit_finishes_opening_before_the_stage_fades(self) -> None:
        main.load_stage(1)
        tile_map = main.stage_map
        x, y = tile_map.position_for_tile(tile_map.exit_position)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self._step(8, pico2d.SDLK_UP)
        self.assertFalse(main.stage.is_complete)
        self.assertEqual(tile_map.exit_elapsed, 0)
        self.assertLessEqual(main.player.collision_bounds[3], tile_map.exit_bounds[2])

        main.stage.has_key = True
        self._step(15, pico2d.SDLK_UP)
        self.assertTrue(main.intersects_solid(tile_map.exit_bounds))
        self.assertFalse(main.stage.is_complete)
        self._step(2)
        self.assertTrue(tile_map.exit_animation_finished)
        self.assertFalse(main.stage.is_complete)
        self.assertIsNone(main.fade_target)
        self._key(pico2d.SDLK_UP)
        self._step(1)
        self._key(pico2d.SDLK_UP, pico2d.SDL_KEYUP)
        self.assertTrue(main.stage.is_complete)
        self.assertEqual(main.fade_target, 2)
        self.assertEqual(main.fade_remaining, main.SCENE_FADE_OUT_SECONDS)

    def test_open_exit_requires_the_whole_actor_width_between_the_jambs(self) -> None:
        for number in range(1, 4):
            with self.subTest(stage=number):
                main.load_stage(number)
                tile_map = next(floor for floor in main.stage.floors if floor.exit_bounds is not None)
                left, right, front, back = tile_map.exit_bounds
                half_width = main.player.COLLISION_WIDTH / 2
                half_height = main.player.COLLISION_HEIGHT / 2
                x = left + half_width
                y = front + 2 - half_height - main.player.SPRITE_FOOT_OFFSET
                center = main.player._collision_bounds(x, y)
                rubbing_jamb = main.player._collision_bounds(x - 1, y)
                self.assertTrue(tile_map.intersects_solid(center))
                self.assertFalse(tile_map.can_exit(center))
                tile_map.update_exit(True, tile_map.EXIT_OPEN_SECONDS)
                self.assertFalse(tile_map.intersects_solid(center))
                self.assertTrue(tile_map.can_exit(center))
                self.assertTrue(tile_map.intersects_solid(rubbing_jamb))
                self.assertFalse(tile_map.can_exit(rubbing_jamb))

    def test_stage1_raised_room_fades_only_nearby_foreground_walls(self) -> None:
        rows = Path(__file__).with_name("fixtures").joinpath("test_map.txt").read_text().splitlines()
        spec = dict(name="Fixture", hint="", rows=rows, patterns={}, devices={}, controls=[], passages=[])
        main._replace_stage(MotionStage(spec, 40, 0, (255, 255, 255)))
        tile_map = main.stage_map
        depth = main.stage.lab_depth
        foreground = (9, 8)
        far_wall = (13, 8)
        main.stage.vision_enabled = False
        self.addCleanup(setattr, main.stage, "vision_enabled", True)

        def move_to(x: float, foot_y: float) -> PerspectiveView:
            main.player.move_to(x, foot_y - main.player.SPRITE_FOOT_OFFSET)
            main.camera.follow(main.player.x, main.player.y)
            return PerspectiveView(main.camera, 128, 108, (x, foot_y))

        def advance(frames: int, view: PerspectiveView) -> None:
            for _ in range(frames):
                self._step(1)
                depth.prepare(view)

        x, y = tile_map.position_for_tile(foreground)
        view = move_to(x, y + 28)
        self.assertEqual(depth.wall_opacity[foreground], 1.0)
        advance(1, view)
        partial_fade = depth.wall_opacity[foreground]
        self.assertGreater(partial_fade, depth.MIN_OPACITY)
        self.assertLess(partial_fade, 1.0)
        advance(16, view)
        self.assertLess(depth.wall_opacity[foreground], partial_fade)
        self.assertEqual(depth.wall_opacity[far_wall], 1.0)
        self.assertTrue(main.intersects_solid(tile_map.bounds_for_tile(foreground)))
        self.assertTrue(main.intersects_solid(tile_map.bounds_for_tile(depth.WORKBENCH)))

        view = move_to(x, y - 32)
        advance(1, view)
        self.assertLess(depth.wall_opacity[foreground], 1.0)
        advance(16, view)
        self.assertEqual(depth.wall_opacity[foreground], 1.0)

        side_wall = (7, 7)
        x, y = tile_map.position_for_tile(side_wall)
        for offset in (-40, 40):
            with self.subTest(offset=offset):
                advance(16, move_to(x + offset, y))
                self.assertEqual(depth.wall_opacity[side_wall], 1.0)

        outer_wall = (21, 19)
        x, y = tile_map.position_for_tile(outer_wall)
        advance(16, move_to(x, y + 28))
        self.assertLess(depth.opacity_at(*outer_wall, True), 1.0)
        self.assertIsNone(depth.opacity_at(*outer_wall, False))
        self.assertTrue(main.intersects_solid(tile_map.bounds_for_tile(outer_wall)))

    def test_f3_toggles_hitboxes_without_restarting_the_stage(self) -> None:
        current_stage = main.stage
        original = main.show_hitboxes
        with patch.object(main, "show_hitboxes", original):
            self._key(pico2d.SDLK_F3)
            self.assertEqual(main.show_hitboxes, not original)
            self._key(pico2d.SDLK_F3, pico2d.SDL_KEYUP)
            self.assertEqual(main.show_hitboxes, not original)
            self._key(pico2d.SDLK_F3)
            self.assertEqual(main.show_hitboxes, original)
            self.assertIs(main.stage, current_stage)

    def test_debug_stage_navigation_uses_fades_and_respects_bounds(self) -> None:
        self._key(pico2d.SDLK_b)
        self.assertIsNone(main.fade_target)
        self._key(pico2d.SDLK_c)
        self._verify_stage_transition(2)
        self._key(pico2d.SDLK_b)
        self._verify_stage_transition(1)
        main.load_stage(3)
        self._key(pico2d.SDLK_c)
        self.assertIsNone(main.fade_target)

    def test_vision_and_camera_toggles_persist_across_stages(self) -> None:
        main.stage.vision_enabled = True
        self.addCleanup(setattr, main.stage, "vision_enabled", True)
        with patch.object(main, "perspective_enabled", True):
            self._key(pico2d.SDLK_q)
            self._key(pico2d.SDLK_v)
            for number in (2, 3):
                main.load_stage(number)
                self.assertFalse(main.stage.vision_enabled)
                self.assertFalse(main.perspective_enabled)
            self._key(pico2d.SDLK_q)
            self.assertTrue(main.stage.vision_enabled)
            self.assertTrue(main.stage.vision.is_visible(
                main.player.x, main.player.y + main.player.SPRITE_FOOT_OFFSET))
