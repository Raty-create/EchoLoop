import sys
import unittest
from contextlib import nullcontext
from collections import deque
from itertools import groupby
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from background_music import MUSIC_VOLUME
from entities.clone import Clone, CloneState
from entities.player import PlayerState
from hud import Hud
from perspective import PerspectiveView
from systems.input_recorder import BASE_AWAKENING_SECONDS, InputFrame, Recording
from title_screen import TitleScreen
from wall_lanterns import LANTERN_TILES, mounted_lantern_tiles
from world_layer import WorldLayer


CAMPAIGN_MAPS = main.STAGES_PATH


class GameFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        fixtures = Path(__file__).with_name("fixtures")
        maps = patch.object(main, "STAGES_PATH", fixtures)
        maps.start()
        self.addCleanup(maps.stop)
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

    def test_play_click_fades_from_the_title_into_a_fresh_stage(self) -> None:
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
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_KP_ENTER)
        self.assertIsNone(main.fade_target)

        self.assertTrue(self._click_title_button("플레이"))
        self.assertEqual(main.fade_target, 1)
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

    def test_title_exit_requires_confirmation_and_accepts_cancel(self) -> None:
        self.addCleanup(main.load_stage, 1)
        main.title_screen = TitleScreen()
        self.assertTrue(self._click_title_button("종료"))
        self.assertEqual(main.title_screen.menu.page, "confirm_exit")
        self.assertTrue(self._click_title_button("아니오"))
        self.assertEqual(main.title_screen.menu.page, "main")
        self.assertTrue(self._click_title_button("종료"))
        self.assertFalse(self._click_title_button("예"))

    @patch.object(main.pico2d_backend, "Mix_Volume")
    @patch.object(main.pico2d_backend, "audio_on", True)
    def test_title_volume_slider_clicks_drags_and_adjusts_the_effect_channels(self, mix_volume) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(setattr, main, "effects_volume", main.effects_volume)
        main.title_screen = TitleScreen()
        menu = main.title_screen.menu
        self.assertTrue(self._click_title_button("설정"))
        self.assertEqual(menu.page, "settings")
        self.assertTrue(self._click_title_button("사운드"))
        self.assertEqual(menu.page, "sound")
        left, right, bottom, top = menu._slider(main.camera.viewport_width, main.camera.viewport_height)
        y = round((bottom + top) / 2)
        mid = round((left + right) / 2)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONDOWN, mid, y)
        self.assertEqual(menu.effects_volume, 50)
        mix_volume.assert_called_with(-1, 64)
        self._title_mouse(pico2d.SDL_MOUSEMOTION, round(left) - 20, y + 50)
        self.assertEqual(menu.effects_volume, 0)
        mix_volume.assert_called_with(-1, 0)
        self._title_mouse(pico2d.SDL_MOUSEMOTION, round(right) + 20, y + 50)
        self.assertEqual(menu.effects_volume, 100)
        mix_volume.assert_called_with(-1, 128)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONUP, mid, y)
        self._title_mouse(pico2d.SDL_MOUSEMOTION, round(right), y)
        self.assertEqual(menu.effects_volume, 50)
        mix_volume.assert_called_with(-1, 64)
        self.assertTrue(self._click_title_button("뒤로"))
        self.assertEqual(menu.page, "settings")
        self.assertTrue(self._click_title_button("사운드"))
        self.assertEqual(menu.effects_volume, 50)

    @patch.object(main.pico2d_backend, "Mix_Volume")
    @patch.object(main.pico2d_backend, "Mix_VolumeMusic")
    @patch.object(main.pico2d_backend, "audio_on", True)
    def test_title_music_slider_adjusts_only_the_background_music(self, mix_volume_music, mix_volume) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(main.set_music_volume, main.music_volume)
        main.title_screen = TitleScreen()
        menu = main.title_screen.menu
        self.assertTrue(self._click_title_button("설정"))
        self.assertTrue(self._click_title_button("사운드"))
        width, height = main.camera.viewport_width, main.camera.viewport_height
        left, right, bottom, top = menu._slider(width, height, "music")
        effects_bottom, effects_top = menu._slider(width, height)[2:]
        self.assertGreater(bottom, effects_top + 20)
        y = round((bottom + top) / 2)
        mid = round((left + right) / 2)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONDOWN, mid, y)
        self.assertEqual((menu.music_volume, main.music_volume), (50, 50))
        mix_volume_music.assert_called_with(32)
        self._title_mouse(pico2d.SDL_MOUSEMOTION, round(left) - 20, y - 60)
        self.assertEqual(main.music_volume, 0)
        mix_volume_music.assert_called_with(0)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONUP, round(right) + 20, y)
        self.assertEqual(main.music_volume, 100)
        mix_volume_music.assert_called_with(MUSIC_VOLUME)
        self._title_mouse(pico2d.SDL_MOUSEMOTION, mid, y)
        self.assertEqual(main.music_volume, 100)
        self.assertEqual(menu.effects_volume, 100)
        mix_volume.assert_not_called()

    def test_title_effects_button_cycles_and_applies_the_screen_effect_level(self) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(setattr, main.effects, "level", main.effects.level)
        main.title_screen = TitleScreen()
        menu = main.title_screen.menu
        self.assertTrue(self._click_title_button("설정"))
        levels = []
        for _ in range(3):
            self.assertTrue(self._click_title_button("화면 효과"))
            levels.append((menu.effects_level, main.effects.level))
        self.assertEqual(levels, [(0.5, 0.5), (0.0, 0.0), (1.0, 1.0)])
        self.assertTrue(self._click_title_button("뒤로"))
        self.assertEqual(menu.page, "main")

    def test_settings_key_guide_shows_only_player_controls_on_title_and_pause(self) -> None:
        self.addCleanup(main.load_stage, 1)
        for paused in (False, True):
            with self.subTest(paused=paused):
                main.load_stage(1)
                if paused:
                    self._key(pico2d.SDLK_ESCAPE)
                    menu = main.pause_menu
                else:
                    main.title_screen = TitleScreen()
                    menu = main.title_screen.menu

                self.assertTrue(self._click_title_button("설정"))
                self.assertTrue(self._click_title_button("키 가이드"))
                self.assertEqual(menu.page, "key_guide")
                with patch.object(pico2d, "draw_rectangle"), patch.object(menu, "_draw_label") as draw_label:
                    menu.draw(main.camera.viewport_width, main.camera.viewport_height)
                labels = [drawn.args[0] for drawn in draw_label.call_args_list]
                self.assertEqual(labels[0], "키 가이드")
                self.assertEqual(labels[1:-1:2], ["↑ ↓ ← →", "Space", "Enter", "F", "R", "Esc"])
                self.assertEqual(labels[-1], "뒤로")

                self._key(pico2d.SDLK_ESCAPE)
                self.assertEqual(menu.page, "settings")
                self.assertTrue(self._click_title_button("키 가이드"))
                self.assertTrue(self._click_title_button("뒤로"))
                self.assertEqual(menu.page, "settings")
                if paused:
                    self.assertIs(main.pause_menu, menu)

    def test_title_hover_grows_and_shrinks_over_multiple_ticks(self) -> None:
        self.addCleanup(main.load_stage, 1)
        main.title_screen = TitleScreen()
        menu = main.title_screen.menu
        x, y = self._title_button_center("플레이")
        self._title_mouse(pico2d.SDL_MOUSEMOTION, x, y)
        self._step(1)
        first_growth = menu._hover["플레이"]
        self.assertGreater(first_growth, 0)
        self._step(1)
        self.assertLess(first_growth, menu._hover["플레이"])
        full_growth = menu._hover["플레이"]
        self._title_mouse(pico2d.SDL_MOUSEMOTION, 0, 0)
        self._step(1)
        first_shrink = menu._hover["플레이"]
        self.assertGreater(first_shrink, 0)
        self.assertLess(first_shrink, full_growth)
        self._step(30)
        self.assertAlmostEqual(menu._hover["플레이"], 0, places=3)

    def test_entering_a_stage_shows_its_number_then_fades_it_away(self) -> None:
        main.load_stage(3)
        banner = main.stage_banner
        self.assertEqual(banner.text, "STAGE 3")
        self.assertEqual(banner.accent, main.STAGES[3][2])
        self.assertEqual(banner.opacity, 1.0)

        # Gameplay is not held back by the banner.
        self._step(round(main.STAGE_FADE_IN_SECONDS * 60) + 1)
        start_x = main.player.x
        self._step(5, pico2d.SDLK_RIGHT)
        self.assertGreater(main.player.x, start_x)

        total = banner.HOLD_SECONDS + banner.FADE_SECONDS
        for _ in range(round(total * 60) + 1):
            main.update(1 / 60)
        self.assertFalse(banner.active)

    def test_stage_banner_is_not_repeated_on_restart_and_waits_while_paused(self) -> None:
        main.load_stage(2)
        banner = main.stage_banner
        self._step(round(banner.HOLD_SECONDS * 60) + 10)
        fading = banner.opacity
        self.assertLess(fading, 1.0)

        self._key(pico2d.SDLK_ESCAPE)
        for _ in range(120):
            main.update(1 / 60)
        self.assertEqual(banner.opacity, fading)
        self._key(pico2d.SDLK_ESCAPE)

        self._key(pico2d.SDLK_r)
        self.assertEqual(main.stage_number, 2)
        self.assertLessEqual(banner.opacity, fading)

    def test_next_stage_and_title_reset_the_stage_banner(self) -> None:
        main.load_stage(2)
        main.stage_banner.update(10.0)
        self.assertFalse(main.stage_banner.active)
        main.load_stage(3)
        self.assertEqual(main.stage_banner.text, "STAGE 3")
        main.show_title()
        self.addCleanup(main.load_stage, 1)
        self.assertFalse(main.stage_banner.active)

    def test_escape_pauses_gameplay_and_echo_timers_until_resumed(self) -> None:
        main.load_stage(3)
        self._step(10, pico2d.SDLK_RIGHT)
        recorded = main.stage.recorder.frame_count
        self._key(pico2d.SDLK_ESCAPE)
        for _ in range(60):
            main.update(1 / 60)
        self.assertEqual(main.stage.recorder.frame_count, recorded)
        self._key(pico2d.SDLK_ESCAPE)
        self._step(10, pico2d.SDLK_RIGHT)
        self.assertEqual(main.stage.recorder.frame_count, recorded + 10)
        self.assertTrue(main.finish_recording())
        self._step(5)
        stage, clone = main.stage, main.stage.clone
        self.assertIsNotNone(clone)
        self._key(pico2d.SDLK_UP)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertIsInstance(main.pause_menu, main.PauseMenu)
        self.assertFalse(main.player.pressed_keys)
        snapshot = ((main.player.x, main.player.y), (clone.x, clone.y), clone.replay_frame,
                    clone.remaining_awakening_seconds)
        self._key(pico2d.SDLK_r)
        self._key(pico2d.SDLK_c)
        self._key(pico2d.SDLK_RETURN)
        for _ in range(120):
            main.update(1 / 60)
        self.assertIs(main.stage, stage)
        self.assertEqual(main.stage_number, 3)
        self.assertEqual(snapshot, ((main.player.x, main.player.y), (clone.x, clone.y), clone.replay_frame,
                                    clone.remaining_awakening_seconds))
        self._key(pico2d.SDLK_ESCAPE)
        self.assertIsNone(main.pause_menu)
        self._step(1)
        self.assertEqual(clone.replay_frame, snapshot[2] + 1)

    def test_pause_keeps_the_stage_music_playing(self) -> None:
        main.music.track = "stage1"
        self.addCleanup(setattr, main.music, "track", None)
        with patch.object(main.music, "fade_out") as fade_out, patch.object(main.music, "stop") as stop:
            self._key(pico2d.SDLK_ESCAPE)
            for _ in range(30):
                main.update(1 / 60)
            self._key(pico2d.SDLK_ESCAPE)
        fade_out.assert_not_called()
        stop.assert_not_called()
        self.assertEqual(main.music.track, "stage1")

    def test_pause_menu_continue_button_resumes_play(self) -> None:
        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(main.pause_menu.page, "main")
        self.assertTrue(self._click_title_button("계속하기"))
        self.assertIsNone(main.pause_menu)
        start_x = main.player.x
        self._step(2, pico2d.SDLK_RIGHT)
        self.assertGreater(main.player.x, start_x)

    def test_pause_menu_returns_to_the_title(self) -> None:
        self.addCleanup(main.load_stage, 1)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertTrue(self._click_title_button("타이틀로 돌아가기"))
        self.assertIsNone(main.pause_menu)
        self.assertEqual(main.fade_target, main.TITLE)
        for _ in range(round(main.SCENE_FADE_OUT_SECONDS * 60) + 1):
            main.update(1 / 60)
        self.assertIsInstance(main.title_screen, TitleScreen)

    def test_pause_menu_quit_requires_confirmation(self) -> None:
        self._key(pico2d.SDLK_ESCAPE)
        self.assertTrue(self._click_title_button("종료"))
        self.assertEqual(main.pause_menu.page, "confirm_exit")
        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(main.pause_menu.page, "main")
        self.assertTrue(self._click_title_button("종료"))
        self.assertTrue(self._click_title_button("아니오"))
        self.assertEqual(main.pause_menu.page, "main")
        self.assertTrue(self._click_title_button("종료"))
        self.assertFalse(self._click_title_button("예"))

    @patch.object(main.pico2d_backend, "Mix_Volume")
    @patch.object(main.pico2d_backend, "audio_on", True)
    def test_pause_settings_share_volume_and_effects_with_the_title(self, mix_volume) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(setattr, main, "effects_volume", main.effects_volume)
        self.addCleanup(setattr, main.effects, "level", main.effects.level)
        self._key(pico2d.SDLK_ESCAPE)
        menu = main.pause_menu
        self.assertTrue(self._click_title_button("설정"))
        self.assertEqual(menu.page, "settings")
        self.assertTrue(self._click_title_button("사운드"))
        left, right, bottom, top = menu._slider(main.camera.viewport_width, main.camera.viewport_height)
        y = round((bottom + top) / 2)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONDOWN, round((left + right) / 2), y)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONUP, round((left + right) / 2), y)
        mix_volume.assert_called_with(-1, 64)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(menu.page, "settings")
        self.assertTrue(self._click_title_button("화면 효과"))
        self.assertEqual(main.effects.level, 0.5)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(menu.page, "main")
        self.assertIs(main.pause_menu, menu)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertIsNone(main.pause_menu)

        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual((main.pause_menu.effects_volume, main.pause_menu.effects_level), (50, 0.5))
        main.show_title()
        self.assertIsNone(main.pause_menu)
        title_menu = main.title_screen.menu
        self.assertEqual((title_menu.effects_volume, title_menu.effects_level), (50, 0.5))

    @patch.object(main.pico2d_backend, "Mix_VolumeMusic")
    @patch.object(main.pico2d_backend, "audio_on", True)
    def test_pause_music_slider_applies_while_paused_and_is_shared_with_the_title(self, mix_volume_music) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(main.set_music_volume, main.music_volume)
        main.music.track = "stage1"
        self.addCleanup(setattr, main.music, "track", None)
        self._key(pico2d.SDLK_ESCAPE)
        menu = main.pause_menu
        self.assertTrue(self._click_title_button("설정"))
        self.assertTrue(self._click_title_button("사운드"))
        left, right, bottom, top = menu._slider(
            main.camera.viewport_width, main.camera.viewport_height, "music"
        )
        y = round((bottom + top) / 2)
        x = round(left + (right - left) / 4)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONDOWN, x, y)
        self._title_mouse(pico2d.SDL_MOUSEBUTTONUP, x, y)
        self.assertEqual(main.music_volume, 25)
        mix_volume_music.assert_called_with(16)
        self.assertEqual(main.music.track, "stage1")

        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(menu.page, "settings")
        self._key(pico2d.SDLK_ESCAPE)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertIsNone(main.pause_menu)
        self._key(pico2d.SDLK_ESCAPE)
        self.assertEqual(main.pause_menu.music_volume, 25)
        main.show_title()
        self.assertEqual(main.title_screen.menu.music_volume, 25)

    def _title_button_center(self, label: str) -> tuple[int, int]:
        menu = main.pause_menu if main.pause_menu is not None else main.title_screen.menu
        left, right, bottom, top = menu._buttons(
            main.camera.viewport_width, main.camera.viewport_height
        )[label]
        return round((left + right) / 2), round((bottom + top) / 2)

    def _click_title_button(self, label: str) -> bool:
        x, y = self._title_button_center(label)
        self.assertTrue(self._title_mouse(pico2d.SDL_MOUSEBUTTONDOWN, x, y))
        return self._title_mouse(pico2d.SDL_MOUSEBUTTONUP, x, y)

    def _title_mouse(self, kind: int, x: int, y: int) -> bool:
        event = SimpleNamespace(type=kind, x=x, y=main.camera.viewport_height - 1 - y,
                                button=pico2d.SDL_BUTTON_LEFT)
        with patch.object(pico2d, "get_events", return_value=[event]):
            return main.handle_events()

    def _key(self, key: int, event_type: int = pico2d.SDL_KEYDOWN) -> None:
        event = SimpleNamespace(type=event_type, key=key)
        with patch.object(pico2d, "get_events", return_value=[event]):
            self.assertTrue(main.handle_events())

    def _step(self, frames: int, key: int | None = None) -> None:
        if key is not None:
            self._key(key)
        for _ in range(frames):
            main.update(1 / 60)
            # Count gameplay ticks: hit-stops and the exit cinematic hold logic still.
            while main.logic_paused():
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

    def _enter_exit(self) -> None:
        if main.stage.is_complete:
            return
        x, y = main.stage_map.position_for_tile(main.stage_map.exit_position)
        step = main.player.SPEED / 60
        approach_y = y - 12 - main.player.SPRITE_FOOT_OFFSET
        self._step(round(abs(approach_y - main.player.y) / step),
                   pico2d.SDLK_UP if approach_y > main.player.y else pico2d.SDLK_DOWN)
        self._step(round(abs(x - main.player.x) / step),
                   pico2d.SDLK_RIGHT if x > main.player.x else pico2d.SDLK_LEFT)
        self._step(24, pico2d.SDLK_UP)

    def _save_switch_recording(self) -> None:
        self._key(pico2d.SDLK_SPACE)
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)

    def _walk_to(self, goal: tuple[int, int]) -> None:
        tile_map = main.stage_map
        player = main.player
        size = tile_map.tile_size
        offset = player.SPRITE_FOOT_OFFSET
        start = int(player.x // size), tile_map.height - 1 - int((player.y + offset) // size)
        speed = player.SPEED / main.LOGIC_FPS
        x, y = tile_map.position_for_tile(start)
        if x != player.x:
            self._step(round(abs(x - player.x) / speed),
                       pico2d.SDLK_RIGHT if x > player.x else pico2d.SDLK_LEFT)
        if y != player.y + offset:
            self._step(round(abs(y - player.y - offset) / speed),
                       pico2d.SDLK_UP if y > player.y + offset else pico2d.SDLK_DOWN)
        self.assertEqual((player.x, player.y + offset), (x, y))

        steps = ((1, 0, pico2d.SDLK_RIGHT), (0, 1, pico2d.SDLK_DOWN),
                 (-1, 0, pico2d.SDLK_LEFT), (0, -1, pico2d.SDLK_UP))
        pending = deque([start])
        routes = {start: None}
        while pending and goal not in routes:
            current = pending.popleft()
            x, y = tile_map.position_for_tile(current)
            for dx, dy, key in steps:
                tile = current[0] + dx, current[1] + dy
                if tile in routes or tile == tile_map.exit_position:
                    continue
                column, row = tile
                if not (0 <= column < tile_map.width and 0 <= row < tile_map.height):
                    continue
                if tile_map.rows[row][column] == "T":
                    continue
                if any(main.intersects_solid(player._collision_bounds(
                    x + dx * distance, y - dy * distance - offset,
                )) for distance in (size / 2, size)):
                    continue
                routes[tile] = current, key
                pending.append(tile)

        self.assertTrue(goal in routes, (main.stage_number, start, goal))
        path = []
        cursor = goal
        while cursor != start:
            cursor, key = routes[cursor]
            path.append(key)
        for key, run in groupby(reversed(path)):
            self._step(round(size / speed) * sum(1 for _ in run), key)
        self.assertIs(main.player, player)
        self.assertEqual((player.x, player.y + offset), tile_map.position_for_tile(goal))

    def _finish_new_stage(self, next_stage: int | None = None) -> None:
        self.assertTrue(main.stage.exit_unlocked)
        x, row = main.stage_map.exit_position
        self._walk_to((x, row + 1))
        self._step(18)
        self._step(15, pico2d.SDLK_UP)
        self.assertTrue(main.stage.is_complete)
        if next_stage is not None:
            self._verify_stage_transition(next_stage)

    @patch.object(main, "play_awakening_warning")
    def test_rebuilt_campaign_clears_all_six_maps(self, play_warning) -> None:
        with patch.object(main, "STAGES_PATH", CAMPAIGN_MAPS):
            self._run_rebuilt_campaign()

    def _run_rebuilt_campaign(self) -> None:
        # The visibility mask is exercised in separate tests. All movement,
        # switches, echoes and transitions here use the normal event loop.
        main.stage.vision_enabled = False
        main.load_stage(1)
        for index, key in enumerate(((6, 8), (5, 46), (59, 7)), 1):
            self._walk_to(key)
            self.assertEqual(len(main.stage.collected_keys), index)
            self.assertEqual(main.stage.exit_unlocked, index == 3)
        self._finish_new_stage(2)

        self._walk_to((8, 7))
        self._walk_to((30, 42))
        self._save_switch_recording()
        self.assertEqual(main.stage.collected_keys, set())
        self._walk_to((8, 7))
        self._walk_to((40, 27))
        self._wait_for(lambda: main.stage.door_open, 900)
        self._walk_to((73, 21))
        self._finish_new_stage(3)

        self._walk_to((15, 24))
        self._save_switch_recording()
        self._walk_to((11, 43))
        self._walk_to((22, 24))
        self._wait_for(lambda: main.stage.door_open)
        self._walk_to((31, 24))
        self._walk_to((33, 27))
        self._walk_to((39, 27))
        self._walk_to((39, 24))
        self._wait_for(lambda: main.stage.echo_disarmed, 1200)
        self._finish_new_stage(4)

        self._walk_to((13, 22))
        self._save_switch_recording()
        self._through_wall(0, (17, 26))
        self._walk_to((23, 31))
        self._save_switch_recording()
        self.assertEqual(len(main.stage.clones), 2)
        self._through_wall(0, (17, 26))
        self._walk_to((29, 26))
        self._wait_for(lambda: main.stage.door_open)
        # Clear the southern dead end first, before the echo can follow through the door.
        for key in ((45, 47), (48, 6), (69, 26)):
            self._walk_to(key)
        self._finish_new_stage(5)

        for tile in ((29, 8), (7, 50), (7, 31)):
            self._walk_to(tile)
            self._key(pico2d.SDLK_f)
            self.assertIsNotNone(main.stage.open_document)
            self._key(pico2d.SDLK_f)
        self.assertFalse(main.stage.can_record)
        for tile in main.stage.sequence_tiles:
            self._walk_to(tile)
            self._step(1, pico2d.SDLK_SPACE)
        self.assertTrue(main.stage.sequence.is_complete)
        self.assertEqual(main.stage.recorder.frame_count, 0)
        self._wait_for(lambda: main.stage.wall.is_open)
        self._walk_to((38, 29))
        self.assertTrue(main.stage.can_record)
        self._walk_to((41, 29))
        self._save_switch_recording()
        self._walk_to((45, 29))
        self._wait_for(lambda: main.stage.walls[1].is_open)
        self._walk_to((51, 29))
        self._save_switch_recording()
        self._walk_to((45, 29))
        self._wait_for(lambda: main.stage.walls[1].is_open)
        self._walk_to((55, 29))
        self._wait_for(lambda: main.stage.walls[2].is_open)
        self._walk_to((58, 36))
        self._save_switch_recording()
        self.assertEqual(len(main.stage.clones), 3)
        self.assertFalse(main.stage.can_record)
        self._walk_to((45, 29))
        self._wait_for(lambda: main.stage.walls[1].is_open)
        self._walk_to((55, 29))
        self._wait_for(lambda: main.stage.walls[2].is_open)
        # Take the southern loop for the second key, then return north before the echoes cut it off.
        for tile in ((62, 29), (63, 45), (74, 51), (73, 36), (65, 23)):
            self._walk_to(tile)
        self._wait_for(lambda: main.stage.door_open)
        self._finish_new_stage(6)

        self._clear_final_relay()
        self._verify_ending_returns_to_title()

    def _wait_for(self, condition, frames: int = 240) -> None:
        for _ in range(frames):
            if condition():
                return
            self._step(1)
        self.assertTrue(condition(), (main.stage_number, main.player.x, main.player.y))

    def _through_wall(self, index: int, approach: tuple[int, int]) -> None:
        self._walk_to(approach)
        self._wait_for(lambda: main.stage.walls[index].is_open)

    def test_debug_stage_navigation_uses_fades_and_respects_bounds(self) -> None:
        self._key(pico2d.SDLK_b)
        self.assertIsNone(main.fade_target)

        main.load_stage(4)
        previous = main.stage
        vision_enabled = previous.vision_enabled
        self._step(1, pico2d.SDLK_RIGHT)
        self._key(pico2d.SDLK_RETURN)
        self.assertEqual(len(previous.clones), 1)
        self._key(pico2d.SDLK_c, pico2d.SDL_KEYUP)
        self.assertIsNone(main.fade_target)

        self._key(pico2d.SDLK_c)
        self._key(pico2d.SDLK_b)
        self._verify_stage_transition(5)
        self.assertEqual(main.stage.vision_enabled, vision_enabled)

        self._key(pico2d.SDLK_b)
        self._verify_stage_transition(4)
        self.assertIsNot(main.stage, previous)
        self.assertEqual(main.stage.clones, [])
        self.assertEqual(main.stage.vision_enabled, vision_enabled)

        main.load_stage(max(main.STAGES))
        self._key(pico2d.SDLK_c)
        self.assertIsNone(main.fade_target)

    def test_v_key_leaves_the_perspective_playfield_and_shake_enabled(self) -> None:
        self._key(pico2d.SDLK_v)
        camera_position = main.camera.x, main.camera.y
        with (
            patch.object(pico2d, "clear_canvas"),
            patch.object(pico2d, "update_canvas"),
            patch.object(main.perspective_renderer, "draw") as draw,
            patch.object(main.hud, "draw"),
            patch.object(main.stage_banner, "draw"),
            patch.object(main.effects, "draw_overlay"),
            patch.object(main.effects, "shake_offset", return_value=(5, -3)),
        ):
            main.render()
        draw.assert_called_once()
        self.assertIs(draw.call_args.args[0], main.camera)
        self.assertEqual(draw.call_args.kwargs["offset"], (5, -3))
        self.assertEqual((main.camera.x, main.camera.y), camera_position)

    def test_perspective_sliding_wall_shadow_matches_the_exposed_panel(self) -> None:
        main.load_stage(4)
        stage = main.stage
        tile = stage._wall_tiles[0]
        x, y = main.stage_map.position_for_tile(tile)
        view = PerspectiveView(main.camera, 128, 108)
        wall = stage.wall
        art = SimpleNamespace(draw_slide_track=lambda *args: None, draw_sliding_panel=lambda *args: None,
                              SLIDING_PANEL_HEIGHT=57)
        with patch.object(main.stage_map, "_zone_art", art):
            closed = WorldLayer()
            main.stage_map.draw_sliding_wall(tile, wall, view, closed)
            self.assertEqual(closed.gate_occluders[0].bounds, wall.bounds)
            wall.update(0.125, True, ())
            moving = WorldLayer()
            main.stage_map.draw_sliding_wall(tile, wall, view, moving)
            self.assertEqual(moving.gate_occluders[0].bounds, (x - 20, x + 20, y, y + 20))
            wall.update(1, True, ())
            opened = WorldLayer()
            main.stage_map.draw_sliding_wall(tile, wall, view, opened)
            self.assertFalse(opened.gate_occluders)

    def test_stage4_to_stage6_barriers_use_the_exit_door_art_in_perspective(self) -> None:
        for number in (4, 5, 6):
            with self.subTest(stage=number):
                main.load_stage(number)
                stage = main.stage
                view = PerspectiveView(main.camera, 128, 108)
                trap = getattr(stage, "trap", None)
                with patch.object(stage, "_draw_tiles"), \
                        patch.object(trap, "draw") if trap is not None else nullcontext(), \
                        patch.object(main.stage_map, "draw_gate") as draw_gate, \
                        patch.object(main.stage_map, "draw_sliding_wall") as draw_sliding_wall:
                    stage._draw_map(view, WorldLayer())
                drawn = [call.args[0] for call in draw_gate.call_args_list]
                self.assertEqual(drawn, list(stage._wall_tiles))
                draw_sliding_wall.assert_not_called()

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
        position = main.player.x, main.player.y
        self._key(pico2d.SDLK_UP)
        main.update(1 / 60)
        # The exit cinematic holds the player while the leaves open on camera.
        self.assertTrue(main.exit_cinematic.active)
        self.assertTrue(main.intersects_solid(tile_map.exit_bounds))
        self._step(1)
        self._key(pico2d.SDLK_UP, pico2d.SDL_KEYUP)
        self.assertFalse(main.exit_cinematic.active)
        self.assertEqual(main.player.x, position[0])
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
        for number in range(1, 7):
            with self.subTest(stage=number):
                main.load_stage(number)
                tile_map = main.stage_map
                left, right, front, back = tile_map.exit_bounds
                half_width = main.player.COLLISION_WIDTH / 2
                half_height = main.player.COLLISION_HEIGHT / 2
                x = left + half_width
                y = front + 2 - half_height - main.player.SPRITE_FOOT_OFFSET
                center = main.player._collision_bounds(x, y)
                rubbing_jamb = main.player._collision_bounds(x - 1, y)
                self.assertTrue(main.intersects_solid(center))
                self.assertFalse(tile_map.can_exit(center))
                tile_map.update_exit(True, tile_map.EXIT_OPEN_SECONDS)
                self.assertFalse(main.intersects_solid(center))
                self.assertTrue(tile_map.can_exit(center))
                self.assertTrue(main.intersects_solid(rubbing_jamb))
                self.assertFalse(tile_map.can_exit(rubbing_jamb))

    def test_stage1_raised_room_fades_only_nearby_foreground_walls(self) -> None:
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
        self.assertLess(depth.opacity_at(*outer_wall), 1.0)
        self.assertTrue(main.intersects_solid(tile_map.bounds_for_tile(outer_wall)))

    def test_all_exits_have_a_wall_backing_and_reset_the_light(self) -> None:
        for stage_number in range(1, 7):
            with self.subTest(stage=stage_number):
                main.load_stage(stage_number)
                tile_map = main.stage_map
                x, row = tile_map.exit_position
                self.assertEqual(tile_map.rows[row - 1][x], tile_map.WALL)
                tile_map.update_exit(True, 1)
                self._key(pico2d.SDLK_r)
                self.assertEqual(tile_map.exit_elapsed, 0)

    def test_lanterns_mount_on_exposed_walls_in_every_stage(self) -> None:
        for stage_number in range(1, 7):
            with self.subTest(stage=stage_number):
                main.load_stage(stage_number)
                mounts = mounted_lantern_tiles(stage_number, main.stage_map)
                self.assertTrue(mounts)
                self.assertEqual(mounts, LANTERN_TILES[stage_number])

    def test_rebuilt_maps_have_an_exit_wall_and_authored_light_mounts(self) -> None:
        with patch.object(main, "STAGES_PATH", CAMPAIGN_MAPS):
            for number in range(1, 7):
                with self.subTest(stage=number):
                    main.load_stage(number)
                    tile_map = main.stage_map
                    column, row = tile_map.exit_position
                    self.assertEqual(tile_map.rows[row - 1][column], tile_map.WALL)
                    mounts = {(x, y - 1) for marker in ("L", "F")
                              for x, y in tile_map._find_tiles(marker)}
                    self.assertGreater(len(mounts), 10)
                    self.assertEqual(set(mounted_lantern_tiles(number, tile_map)), mounts)

    def test_campaign_spike_traps_leave_a_lane_to_walk_past(self) -> None:
        with patch.object(main, "STAGES_PATH", CAMPAIGN_MAPS):
            for number, count in ((4, 2), (5, 2), (6, 1)):
                with self.subTest(stage=number):
                    main.load_stage(number)
                    rows = main.stage_map.rows
                    traps = main.stage_map._find_tiles("T")
                    self.assertEqual(len(main.stage.traps), count)
                    for column, row in traps:
                        sides = ((rows[row][column - 1], rows[row][column + 1]),
                                 (rows[row - 1][column], rows[row + 1][column]))
                        self.assertTrue(any(all(tile == "." for tile in pair) for pair in sides))

    def test_stage5_failure_restarts_at_the_unlocked_recording_pad(self) -> None:
        with patch.object(main, "STAGES_PATH", CAMPAIGN_MAPS):
            main.load_stage(5)
            stage = main.stage
            stage.vision_enabled = False
            for tile in stage.sequence_tiles:
                x, y = main.stage_map.position_for_tile(tile)
                main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
                self._step(1, pico2d.SDLK_SPACE)
                self._step(1)
            self._wait_for(lambda: stage.wall.is_open)
            self._walk_to(stage.recording_pad)
            origin = stage.recording_start
            self._walk_to((41, 29))
            self._save_switch_recording()
            self.assertEqual(len(stage.clones), 1)
            stage._fail(main.player, "테스트")
            self._step(stage.FAILURE_DISPLAY_FRAMES)
            self.assertIsNot(main.stage, stage)
            self.assertTrue(main.stage.sequence.is_complete)
            self.assertTrue(main.stage.wall.is_open)
            self.assertTrue(main.stage.can_record)
            self.assertEqual(main.stage.clones, [])
            self.assertEqual((main.player.x, main.player.y), origin)
            self._key(pico2d.SDLK_r)
            self.assertFalse(main.stage.sequence.is_complete)
            self.assertEqual((main.player.x, main.player.y), main.stage_map.player_start_position())

    def test_stage3_remembers_exploration_across_recordings_and_hides_occluded_echoes(self) -> None:
        main.load_stage(3)
        stage = main.stage
        m = main.stage_map
        switch = m.position_for_tile(stage.switch_position)
        self.assertFalse(stage.vision.is_explored(*switch))
        main.player.move_to(switch[0], switch[1] - main.player.SPRITE_FOOT_OFFSET)
        self._step(1)
        self.assertTrue(stage.vision.is_visible(*switch))
        self._key(pico2d.SDLK_RETURN)
        self.assertTrue(stage.vision.is_explored(*switch))
        self.assertFalse(stage.vision.is_visible(*switch))
        stage.clone.move_to(switch[0], switch[1] - stage.clone.SPRITE_FOOT_OFFSET)
        layer = WorldLayer()
        with patch.object(m, "draw"), patch.object(stage.trap, "draw"):
            stage.draw(PerspectiveView(main.camera, 128, 108), layer)
        self.assertEqual(layer.actors, [])
        self._key(pico2d.SDLK_r)
        self.assertFalse(main.stage.vision.is_explored(*switch))

    def test_enter_creates_echo_from_a_route_that_ends_away_from_the_switch(self) -> None:
        for number in (2, 3):
            with self.subTest(stage=number):
                main.load_stage(number)
                start = main.stage_map.player_start_position()
                self._step(10, pico2d.SDLK_LEFT)
                recorded_end = (main.player.x, main.player.y)
                self.assertNotEqual(recorded_end, start)

                self._key(pico2d.SDLK_RETURN)
                clone = main.stage.clones[0] if number == 2 else main.stage.clone
                self.assertIsNotNone(clone)
                self.assertEqual((main.player.x, main.player.y), start)
                self._step(20)
                self.assertEqual((clone.x, clone.y), recorded_end)
                self.assertFalse(main.stage.door_open)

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

    def test_release_ignores_debug_keys_and_keeps_stage_restart(self) -> None:
        main.load_stage(2)
        current_stage = main.stage
        hitboxes = main.show_hitboxes
        vision_enabled = current_stage.vision_enabled
        with patch.object(main, "DEBUG_KEYS_ENABLED", False):
            for key in (pico2d.SDLK_b, pico2d.SDLK_c, pico2d.SDLK_F3, pico2d.SDLK_q):
                with self.subTest(key=key):
                    self._key(key)
                    self._key(key, pico2d.SDL_KEYUP)
                    self.assertIsNone(main.fade_target)
                    self.assertIs(main.stage, current_stage)
                    self.assertEqual(main.show_hitboxes, hitboxes)
                    self.assertEqual(main.stage.vision_enabled, vision_enabled)

            self._key(pico2d.SDLK_r)
            self.assertIsNot(main.stage, current_stage)
            self.assertEqual(main.stage_number, 2)

    def test_q_toggles_vision_for_all_stages_and_preserves_debug_mode(self) -> None:
        self.addCleanup(lambda: setattr(main.stage, "vision_enabled", True))
        for number in range(1, 7):
            with self.subTest(stage=number):
                main.load_stage(number)
                stage = main.stage
                self.assertTrue(stage.vision_enabled)
                feet = main.player.x, main.player.y + main.player.SPRITE_FOOT_OFFSET
                self.assertTrue(stage.vision.is_visible(*feet))
                self._key(pico2d.SDLK_q)
                self.assertFalse(stage.vision_enabled)
                self._key(pico2d.SDLK_q, pico2d.SDL_KEYUP)
                self.assertFalse(stage.vision_enabled)
                self.assertIs(main.stage, stage)
                self._key(pico2d.SDLK_r)
                self.assertFalse(main.stage.vision_enabled)
                main.load_stage(number)
                self.assertFalse(main.stage.vision_enabled)
                self.assertFalse(main.stage.vision.is_explored(*feet))
                self._key(pico2d.SDLK_q)
                self.assertTrue(main.stage.vision_enabled)
                self.assertTrue(main.stage.vision.is_visible(*feet))

    def test_releasing_the_switch_cannot_close_a_door_on_the_player(self) -> None:
        for number in (2, 3):
            with self.subTest(stage=number):
                main.load_stage(number)
                tile_map = main.stage_map
                switch_x, switch_y = tile_map.position_for_tile(main.stage.switch_position)
                offset = main.player.SPRITE_FOOT_OFFSET
                clone = Clone(
                    Recording((InputFrame(frozenset(), True),)),
                    switch_x, switch_y - offset,
                    tile_map.width * tile_map.tile_size,
                    tile_map.height * tile_map.tile_size,
                    main.intersects_solid,
                )
                if number == 2:
                    main.stage.clones.append(clone)
                else:
                    main.stage.clone = clone
                door = tile_map._find_tiles(tile_map.DOOR)[0]
                door_x, door_y = tile_map.position_for_tile(door)
                main.player.move_to(door_x - tile_map.tile_size, door_y - offset)
                self._step(1)
                self.assertTrue(main.stage.switch_active)
                self._step(10, pico2d.SDLK_RIGHT)
                self.assertEqual(main.player.x, door_x)

                clone.move_to(switch_x - 80, switch_y - offset)
                self._step(1)
                self.assertFalse(main.stage.switch_active)
                self.assertTrue(main.stage.door_open)
                self.assertEqual(main.stage._door_motion.open_fraction, 1.0)
                self._step(10, pico2d.SDLK_RIGHT)
                self.assertFalse(main.player.overlaps(tile_map.bounds_for_tile(door)))
                self.assertFalse(main.stage.door_open)

    def test_switches_animate_doors_and_reverse_from_the_current_position(self) -> None:
        for number in range(2, 7):
            with self.subTest(stage=number):
                main.load_stage(number)
                if number == 6:
                    main.stage.route_transferred = True
                switch = main.stage_map._find_tiles(main.stage_map.SWITCH)
                switch_x, switch_y = main.stage_map.position_for_tile(max(switch))
                main.player.move_to(switch_x, switch_y - main.player.SPRITE_FOOT_OFFSET)
                motion = main.stage._door_motion
                self._step(4, pico2d.SDLK_SPACE)
                self.assertTrue(main.stage.door_open)
                opening_position = motion.open_fraction
                self.assertTrue(0 < opening_position < 1)

                self._step(1)
                self.assertFalse(main.stage.door_open)
                self.assertTrue(0 < motion.open_fraction < opening_position)
                self._step(1, pico2d.SDLK_SPACE)
                self.assertAlmostEqual(motion.open_fraction, opening_position)

                self._step(15, pico2d.SDLK_SPACE)
                self.assertEqual(motion.open_fraction, 1)
                self._step(15)
                self.assertEqual(motion.open_fraction, 0)

    @patch.object(main, "play_awakening_warning")
    def test_continuous_play_from_stage1_to_stage6_clear(self, play_warning) -> None:
        self._step(5, pico2d.SDLK_DOWN)
        self._step(50, pico2d.SDLK_LEFT)
        self._step(210, pico2d.SDLK_RIGHT)
        self._enter_exit()
        self._verify_stage_transition(2)

        self._step(30, pico2d.SDLK_RIGHT)
        self._step(59, pico2d.SDLK_DOWN)
        self._key(pico2d.SDLK_SPACE)
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self._step(1, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_LEFT)
        self._step(210, pico2d.SDLK_RIGHT)
        self._enter_exit()
        self._verify_stage_transition(3)
        self.assertEqual((main.camera.world_width, main.camera.world_height), (1440, 880))

        self._step(31, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        timer = Hud.awakening_timer(main.stage)
        self.assertEqual(timer[0], "예상 각성")
        self.assertAlmostEqual(timer[1], 15 - 111 / 60)
        self._key(pico2d.SDLK_SPACE)
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self._step(31, pico2d.SDLK_UP)
        self._step(50, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        self._step(100, pico2d.SDLK_RIGHT)
        self.assertTrue(main.stage.has_key)
        self._step(30, pico2d.SDLK_UP)
        self._step(90, pico2d.SDLK_RIGHT)
        self._step(30, pico2d.SDLK_DOWN)
        seconds_to_warning = main.stage.clone.remaining_awakening_seconds - 1
        self._step(round(seconds_to_warning * 60))
        play_warning.assert_called_once()
        self.assertIs(main.stage.clone.clone_state, CloneState.WARNING)
        self.assertEqual(Hud.awakening_timer(main.stage), ("각성까지", 1.0))
        self._step(60)
        self.assertIs(main.stage.clone.clone_state, CloneState.CHASE)
        self._step(320)
        self.assertTrue(main.stage.exit_unlocked)
        self._step(30, pico2d.SDLK_DOWN)
        self._step(40, pico2d.SDLK_RIGHT)
        self._step(80, pico2d.SDLK_UP)
        self._enter_exit()
        self.assertTrue(main.stage.is_complete)
        self.assertTrue(main.stage.is_complete)
        self._verify_stage_transition(4)

        self._step(1, pico2d.SDLK_UP)
        self._step(20, pico2d.SDLK_RIGHT)
        self._step(20, pico2d.SDLK_DOWN)
        self._key(pico2d.SDLK_SPACE)
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self.assertEqual(len(main.stage.clones), 1)
        self.assertTrue(main.stage.can_record)
        self._step(1, pico2d.SDLK_UP)
        self._step(110, pico2d.SDLK_RIGHT)
        self._step(20, pico2d.SDLK_DOWN)
        self._key(pico2d.SDLK_SPACE)
        self._key(pico2d.SDLK_RETURN)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self.assertEqual(len(main.stage.clones), 2)
        self.assertFalse(main.stage.can_record)
        self._step(1, pico2d.SDLK_UP)
        self._step(220, pico2d.SDLK_RIGHT)
        self._enter_exit()
        self.assertTrue(main.stage.is_complete)
        self.assertTrue(main.stage.is_complete)
        self._verify_stage_transition(5)

        # Each route starts from spawn. Row changes line up with the offset gates.
        self._step(1, pico2d.SDLK_UP)
        self._step(20, pico2d.SDLK_RIGHT)
        self._step(20, pico2d.SDLK_DOWN)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertEqual(main.stage.sequence.entered, (0,))
        self.assertFalse(main.stage.wall.is_open)
        self._step(20, pico2d.SDLK_UP)
        self._step(1, pico2d.SDLK_SPACE)
        self._step(20, pico2d.SDLK_RIGHT)
        self._step(1, pico2d.SDLK_SPACE)
        self._step(30, pico2d.SDLK_LEFT)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertTrue(main.stage.sequence.is_complete)
        self._step(90, pico2d.SDLK_RIGHT)
        self._step(20, pico2d.SDLK_UP)
        self._save_switch_recording()
        self.assertTrue(main.stage.sequence.is_complete)
        self.assertTrue(main.stage.wall.is_open)
        self._step(100)
        self._step(1, pico2d.SDLK_UP)
        self._step(100, pico2d.SDLK_RIGHT)
        self._step(20, pico2d.SDLK_DOWN)
        self._step(80, pico2d.SDLK_RIGHT)
        self._save_switch_recording()

        self.assertEqual(len(main.stage.clones), 2)
        self.assertTrue(main.stage.can_record)
        for recording in (True, False):
            self._step(100)
            self._step(1, pico2d.SDLK_UP)
            self._step(100, pico2d.SDLK_RIGHT)
            self._step(20, pico2d.SDLK_DOWN)
            self._step(80, pico2d.SDLK_RIGHT)
            self._step(30, pico2d.SDLK_UP)
            self._step(70, pico2d.SDLK_RIGHT)
            if recording:
                self.assertFalse(main.stage.door_open)
                self._step(20, pico2d.SDLK_DOWN)
                self._save_switch_recording()
        self.assertEqual(len(main.stage.clones), 3)
        self.assertFalse(main.stage.can_record)
        self._step(10, pico2d.SDLK_RIGHT)
        self.assertTrue(main.stage.has_key)
        self._step(10, pico2d.SDLK_DOWN)
        self._wait_for(lambda: main.stage.door_open)
        self.assertEqual(len(main.stage.active_switches), 7)
        self.assertTrue(all(wall.is_open for wall in main.stage.walls))
        self._step(40, pico2d.SDLK_RIGHT)
        self._enter_exit()
        self.assertTrue(main.stage.is_complete)
        self.assertTrue(main.stage.is_complete)
        self._verify_stage_transition(6)

        self._clear_final_relay()
        self.assertTrue(main.stage.is_complete)
        self._verify_ending_returns_to_title()

    def test_stage4_two_echoes_hold_separate_plates_to_clear(self) -> None:
        main.load_stage(4)
        first, second = main.stage.switch_positions
        self._walk_to(first)
        self._save_switch_recording()
        self.assertEqual(len(main.stage.clones), 1)
        self._through_wall(0, (9, 8))
        self._walk_to(second)
        self.assertEqual(main.stage.active_switches, {first})
        self.assertFalse(main.stage.door_open)
        self._save_switch_recording()
        self.assertEqual(len(main.stage.clones), 2)
        self.assertFalse(main.stage.active_switches)
        self.assertFalse(main.stage.wall.is_open)
        self._through_wall(0, (9, 8))
        self._walk_to((18, 8))
        self._wait_for(lambda: main.stage.door_open)
        self.assertEqual(main.stage.active_switches, {first, second})
        self._walk_to(main.stage_map.key_position)
        self._finish_new_stage()
        self.assertTrue(main.stage.is_complete)

    def _run_frames(self, frames: int) -> None:
        for _ in range(frames):
            main.update(1 / 60)

    def _verify_ending_returns_to_title(self) -> None:
        """After the final exit opens: fade to the monologue, then back to the title."""
        self.assertIsNone(main.ending_screen)
        self._wait_for(lambda: main.fade_target == main.ENDING, 600)
        self.assertEqual(main.stage_number, 6)
        self._key(pico2d.SDLK_SPACE)
        fade_frames = round(main.ENDING_FADE_SECONDS * 60)
        for _ in range(fade_frames):
            if main.ending_screen is not None:
                break
            self.assertEqual(main.fade_target, main.ENDING)
            main.update(1 / 60)
        ending = main.ending_screen
        self.assertIsNotNone(ending)
        self.assertIsNone(main.title_screen)
        self.assertIsNone(main.fade_target)
        self.assertEqual(main.fade_remaining, main.ENDING_FADE_SECONDS)
        # Keys are ignored while the black screen fades in.
        self._key(pico2d.SDLK_SPACE)
        self._run_frames(fade_frames)
        self.assertIsNone(main.fade_remaining)
        self.assertEqual((ending.page, ending.page_elapsed), (0, 0.0))

        self._run_frames(round(ending.total_seconds * 60) - 1)
        self.assertFalse(ending.finished)
        self.assertIsNone(main.fade_target)
        self._run_frames(1)
        self.assertTrue(ending.finished)
        self.assertEqual(main.fade_target, main.TITLE)
        self._run_frames(fade_frames)
        self.assertIsNone(main.ending_screen)
        self.assertIsInstance(main.title_screen, TitleScreen)
        self.assertEqual(main.fade_remaining, main.ENDING_FADE_SECONDS)
        self._run_frames(fade_frames)
        self.assertIsNone(main.fade_remaining)

        self.assertTrue(self._click_title_button("플레이"))
        self._run_frames(round(main.SCENE_FADE_OUT_SECONDS * 60))
        self.assertIsNone(main.title_screen)
        self.assertEqual(main.stage_number, 1)
        self.assertFalse(main.stage.is_complete)

    def test_ending_keys_skip_pages_and_return_to_the_title(self) -> None:
        main.show_ending()
        ending = main.ending_screen
        self._run_frames(30)
        opacity = ending.opacity
        self._key(pico2d.SDLK_RETURN)
        self.assertEqual(ending.page, 0)
        self.assertAlmostEqual(ending.opacity, opacity)
        self._key(pico2d.SDLK_SPACE)
        self.assertEqual((ending.page, ending.page_elapsed), (1, 0.0))
        for _ in range(2 * len(ending.PAGES)):
            self._key(pico2d.SDLK_SPACE)
        self.assertTrue(ending.finished)
        self._run_frames(1)
        self.assertEqual(main.fade_target, main.TITLE)
        self._run_frames(round(main.ENDING_FADE_SECONDS * 60))
        self.assertIsInstance(main.title_screen, TitleScreen)
        self.assertIsNone(main.ending_screen)

    def test_ending_monologue_pages_fit_on_screen(self) -> None:
        from ending_screen import EndingScreen
        self.assertGreaterEqual(len(EndingScreen.PAGES), 5)
        for lines in EndingScreen.PAGES:
            self.assertTrue(1 <= len(lines) <= 3)
            self.assertTrue(all(0 < len(line) <= 34 for line in lines), lines)

    def _clear_final_relay(self) -> None:
        """Clear stage 6 the intended way: three echoes cover four plates."""
        stage = main.stage
        for tile in ((11, 10), (5, 23), (13, 29)):
            self._walk_to(tile)
            self._key(pico2d.SDLK_f)
            self.assertIsNotNone(stage.open_document)
            self._key(pico2d.SDLK_f)
        self.assertFalse(stage.can_record)
        for tile in stage.sequence_tiles:
            self._walk_to(tile)
            self._step(1, pico2d.SDLK_SPACE)
        self.assertTrue(stage.sequence.is_complete)
        self._wait_for(lambda: stage.wall.is_open)
        self._walk_to(stage.recording_pad)
        self.assertTrue(stage.can_record)

        # The first two echoes hold A and B so that a third one can cross the linked gate.
        for plate in stage.linked_plates:
            self._walk_to(plate)
            self._save_switch_recording()
        # The last echo crosses, holds the vault plate while the player loots the vault,
        # then moves to C after the player has transferred power, and awakens there.
        self._through_wall(1, (25, 19))
        self.assertFalse(stage.walls[2].is_open)
        self._walk_to(stage.vault_plate)
        self._key(pico2d.SDLK_SPACE)
        self._step(9 * 60 - stage.recorder.frame_count)
        self.assertTrue(stage.walls[2].is_open)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self._walk_to(stage.exit_plate)
        self.assertGreater(stage.recorder.awakening_seconds, stage.recorder.frame_count / 60 + 1)
        self._save_switch_recording()
        self.assertEqual(len(stage.clones), 3)
        self.assertFalse(stage.can_record)
        relay = stage.clones[-1]

        self._through_wall(1, (25, 19))
        self._through_wall(2, (37, 13))
        for key in main.stage_map.key_locations:
            self._walk_to(key)
        self.assertTrue(stage.has_key)
        self.assertFalse(stage.exit_unlocked)
        self._walk_to((37, 13))
        self.assertFalse(stage.door_open)
        self._walk_to(stage.router_tile)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertTrue(stage.route_transferred, stage.router_feedback)
        self._walk_to((37, 25))
        self._wait_for(lambda: stage.door_open)
        self.assertIn(stage.exit_plate, stage.active_switches)
        # Wait past the spikes; the relay echo awakens on C, latching the door, and follows.
        self._walk_to((45, 25))
        self._wait_for(lambda: relay.clone_state is CloneState.CHASE)
        self.assertTrue(stage.door_open)
        self._wait_for(lambda: stage.echo_disarmed, 600)
        self.assertIsNone(stage.failure_reason)
        self.assertNotIn(relay, stage.clones)
        self.assertTrue(stage.exit_unlocked)
        self._finish_new_stage()

    def _unlock_stage6_recording(self) -> None:
        stage = main.stage
        offset = main.player.SPRITE_FOOT_OFFSET
        for tile in stage.sequence_tiles:
            x, y = main.stage_map.position_for_tile(tile)
            main.player.move_to(x, y - offset)
            self._step(1, pico2d.SDLK_SPACE)
            self._step(1)
        self._wait_for(lambda: stage.wall.is_open)
        x, y = main.stage_map.position_for_tile(stage.recording_pad)
        main.player.move_to(x, y - offset)
        self._step(1)
        self.assertTrue(stage.can_record)

    def _place_stage6_echo(self, tile: tuple[int, int]) -> Clone:
        x, y = main.stage_map.position_for_tile(tile)
        echo = Clone(Recording((InputFrame(frozenset(), True),)),
                     x, y - Clone.SPRITE_FOOT_OFFSET, main.camera.world_width,
                     main.camera.world_height, main.stage.intersects_solid)
        main.stage.clones.append(echo)
        return echo

    def test_stage6_has_more_plates_than_echoes(self) -> None:
        main.load_stage(6)
        stage = main.stage
        plates = {*stage.linked_plates, stage.vault_plate, stage.exit_plate}
        self.assertEqual(len(plates), 4)
        self.assertEqual(stage.MAX_CLONES, 3)
        self.assertEqual(len(stage.walls), 3)
        self.assertEqual(stage._barrier_switches(1), stage.linked_plates)
        self.assertEqual(stage._barrier_switches(2), (stage.vault_plate,))
        self.assertEqual(stage._barrier_switches(3), (stage.exit_plate,))

    def test_stage6_hud_gauge_counts_down_to_the_replaying_echo_while_recording(self) -> None:
        main.load_stage(6)
        stage = main.stage
        self._unlock_stage6_recording()
        self._step(10, pico2d.SDLK_RIGHT)
        self._save_switch_recording()
        echo = stage.clones[0]
        # Moving while recording the next echo lowers its prediction, not this echo's timer.
        self._step(30, pico2d.SDLK_LEFT)
        self.assertTrue(stage.can_record)
        prediction = stage.recorder.awakening_seconds
        self.assertLess(prediction, BASE_AWAKENING_SECONDS)
        self.assertEqual(Hud.next_prediction(stage), prediction)
        self.assertEqual(Hud.awakening_timer(stage),
                         ("첫 각성까지", echo.remaining_awakening_seconds))

        ticks = 0
        while echo.clone_state is not CloneState.CHASE:
            self.assertEqual(Hud.awakening_timer(stage)[1], echo.remaining_awakening_seconds)
            self._step(1)
            ticks += 1
        self.assertEqual(ticks, round(echo.recording.awakening_seconds * 60) - 30)
        self.assertTrue(stage.can_record)

    def test_stage6_linked_gate_needs_both_plates_and_keys_hold_nothing_open(self) -> None:
        main.load_stage(6)
        stage = main.stage
        first, second = stage.linked_plates
        x, y = main.stage_map.position_for_tile(second)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self._key(pico2d.SDLK_SPACE)
        self._step(20)
        self.assertEqual(stage.active_switches, {second})
        self.assertFalse(stage.walls[1].is_open)

        self._place_stage6_echo(first)
        self._step(20)
        self.assertEqual(stage.active_switches, {first, second})
        self.assertTrue(stage.walls[1].is_open)
        self.assertFalse(stage.wall.is_open)

        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        stage.collected_keys.update(main.stage_map.key_locations)
        stage.has_key = True
        self._step(20)
        self.assertEqual(stage.active_switches, {first})
        self.assertFalse(any(wall.is_open for wall in stage.walls))
        self.assertFalse(stage.door_open)

    def test_stage6_vault_gate_opens_only_while_the_diamond_plate_is_held(self) -> None:
        main.load_stage(6)
        stage = main.stage
        x, y = main.stage_map.position_for_tile(stage.vault_plate)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self._key(pico2d.SDLK_SPACE)
        self._step(20)
        self.assertTrue(stage.walls[2].is_open)
        self.assertFalse(stage.walls[1].is_open)
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self._step(20)
        self.assertFalse(stage.walls[2].is_open)

    def test_stage6_player_cannot_hold_the_vault_or_exit_plate_and_reach_its_gate(self) -> None:
        main.load_stage(6)
        stage = main.stage
        stage.vision_enabled = False
        stage.route_transferred = True
        for plate, index, approach in ((stage.vault_plate, 2, (37, 13)), (stage.exit_plate, 3, (37, 25))):
            with self.subTest(plate=plate):
                x, y = main.stage_map.position_for_tile(plate)
                main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
                self._key(pico2d.SDLK_SPACE)
                self._step(20)
                gate_open = lambda: stage.door_open if index == 3 else stage.walls[index].is_open
                self.assertTrue(gate_open())
                self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
                self._walk_to(approach)
                self.assertFalse(gate_open())
                self._step(20, pico2d.SDLK_RIGHT)
                self.assertLess(main.player.x, main.stage_map.position_for_tile(approach)[0] + 10)

    def test_stage6_awakening_latches_linked_wall_only_when_both_plates_are_powered(self) -> None:
        for second_held in (False, True):
            with self.subTest(second_held=second_held):
                main.load_stage(6)
                stage = main.stage
                stage.vision_enabled = False
                first, second = stage.linked_plates
                if second_held:
                    x, y = main.stage_map.position_for_tile(second)
                    main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
                    self._key(pico2d.SDLK_SPACE)
                clone = self._place_stage6_echo(first)
                clone._elapsed_frames = clone._awakening_frame - 21
                self._step(20)
                self.assertEqual(stage.walls[1].is_open, second_held)
                self._step(1)
                self.assertIs(clone.clone_state, CloneState.CHASE)
                clone.remove()
                self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
                self._step(20)
                self.assertFalse(stage.active_switches)
                self.assertFalse(stage.route_transferred)
                self.assertEqual(stage.walls[1].is_open, second_held)
                self.assertFalse(stage.door_open)

    def test_stage6_router_requires_a_and_b_held_and_c_empty(self) -> None:
        main.load_stage(6)
        stage = main.stage
        x, y = main.stage_map.position_for_tile(stage.router_tile)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertIn("A와 B", stage.router_feedback)
        self.assertFalse(stage.route_transferred)
        self._step(1)

        for plate in stage.linked_plates:
            self._place_stage6_echo(plate)
        relay = self._place_stage6_echo(stage.exit_plate)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertIn("C는 비어", stage.router_feedback)
        self.assertFalse(stage.door_open)
        relay.remove()
        self._step(1)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertTrue(stage.route_transferred)
        self.assertFalse(stage.door_open)
        self._place_stage6_echo(stage.exit_plate)
        self._step(20)
        self.assertTrue(stage.door_open)
        self.assertTrue(stage.walls[1].is_open)
        self.assertFalse(stage.walls[2].is_open)

    def test_stage6_echo_awakening_on_c_latches_the_door_only_after_transfer(self) -> None:
        for transferred in (False, True):
            with self.subTest(transferred=transferred):
                main.load_stage(6)
                stage = main.stage
                stage.vision_enabled = False
                stage.route_transferred = transferred
                relay = self._place_stage6_echo(stage.exit_plate)
                relay._elapsed_frames = relay._awakening_frame - 21
                self._step(20)
                self.assertEqual(stage.door_open, transferred)
                self._step(1)
                self.assertIs(relay.clone_state, CloneState.CHASE)
                relay.remove()
                self._step(20)
                self.assertEqual(stage.door_open, transferred)

    def test_stage6_trap_returns_a_replaying_echo_slot_and_recording_resets_the_kill(self) -> None:
        main.load_stage(6)
        self._unlock_stage6_recording()
        self._step(1)
        self._key(pico2d.SDLK_RETURN)
        trap = main.stage.trap
        clone = main.stage.clones[0]
        clone.move_to(trap.x, trap.y - clone.SPRITE_FOOT_OFFSET)
        self._step(1)
        self.assertEqual(main.stage.clones, [])
        self.assertIs(clone.clone_state, CloneState.DEAD)
        self.assertTrue(main.stage.can_record)
        self.assertFalse(main.stage.echo_disarmed)
        self.assertFalse(main.stage.exit_unlocked)
        main.stage.echo_disarmed = True
        self._step(1)
        self._key(pico2d.SDLK_RETURN)
        self.assertEqual(len(main.stage.clones), 1)
        self.assertFalse(main.stage.echo_disarmed)
        self.assertIs(clone.clone_state, CloneState.DEAD)
        self._step(60)
        self.assertIs(clone.clone_state, CloneState.REMOVED)
        self.assertEqual(len(main.stage.clones), 1)

    def test_stage6_trap_kills_the_player_and_restarts_the_stage(self) -> None:
        main.load_stage(6)
        trap = main.stage.trap
        main.player.move_to(trap.x - 40, trap.y - main.player.SPRITE_FOOT_OFFSET)
        self._step(8, pico2d.SDLK_RIGHT)
        self.assertIn("가시 함정", main.stage.failure_reason)
        self.assertEqual(main.player.state, PlayerState.DEAD)
        failed_stage = main.stage
        for _ in range(failed_stage.FAILURE_DISPLAY_FRAMES):
            self._step(1)
            if main.stage is not failed_stage:
                break
        self.assertEqual(main.stage_number, 6)
        self.assertFalse(main.stage.echo_disarmed)

    def test_late_stages_allow_unlimited_time_without_active_echoes(self) -> None:
        for number in (5, 6):
            with self.subTest(stage=number):
                main.load_stage(number)
                stage = main.stage
                for _ in range(45 * 60):
                    stage.update(main.player)
                self.assertIsNone(stage.failure_reason)
                self.assertFalse(stage.is_complete)
                self.assertEqual(stage.clones, [])

    def test_stage5_sequence_wrong_input_resets_and_held_space_does_not_advance(self) -> None:
        main.load_stage(5)
        first, second, third, fourth = main.stage.sequence_tiles

        def move_to(tile: tuple[int, int]) -> None:
            x, y = main.stage_map.position_for_tile(tile)
            main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)

        move_to(second)
        self._key(pico2d.SDLK_SPACE)
        self._step(20)
        self.assertEqual(main.stage.sequence.entered, (1,))
        self.assertIn(second, main.stage.active_switches)
        move_to(first)
        self._step(1)
        self.assertEqual(main.stage.sequence.entered, (1,))
        self._key(pico2d.SDLK_SPACE, pico2d.SDL_KEYUP)
        self._step(1)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertEqual(main.stage.sequence.entered, (1, 0))
        self._step(1)
        move_to(third)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertEqual(main.stage.sequence.entered, (1, 0, 2))
        self._step(1)
        move_to(fourth)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertEqual(main.stage.sequence.entered, ())
        self.assertFalse(main.stage.active_switches)
        self.assertTrue(main.stage.sequence.rejected)
        self.assertFalse(main.stage.wall.is_open)
        self.assertEqual(main.stage.sequence_notice, "순서가 틀렸습니다")
        self.assertGreater(main.effects._shake, 0)
        self.assertIsNotNone(main.effects._vignette)
        self._step(1)
        move_to(first)
        self._step(1, pico2d.SDLK_SPACE)
        self.assertEqual(main.stage.sequence.entered, (0,))
        self.assertFalse(main.stage.sequence.rejected)

    def test_stage5_pressing_a_lit_sequence_button_again_turns_it_off(self) -> None:
        main.load_stage(5)
        first, second, *_ = main.stage.sequence_tiles
        x, y = main.stage_map.position_for_tile(second)
        main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
        self._step(1, pico2d.SDLK_SPACE)
        self._step(1)
        self.assertEqual(main.stage.sequence.entered, (1,))
        self.assertIn(second, main.stage.active_switches)
        self._step(1, pico2d.SDLK_SPACE)
        self._step(1)
        self.assertEqual(main.stage.sequence.entered, ())
        self.assertNotIn(second, main.stage.active_switches)
        self.assertFalse(main.stage.sequence.rejected)

    def test_stage5_wrong_order_notice_fades_after_a_moment(self) -> None:
        main.load_stage(5)
        for index in (1, 0, 2, 3):
            x, y = main.stage_map.position_for_tile(main.stage.sequence_tiles[index])
            main.player.move_to(x, y - main.player.SPRITE_FOOT_OFFSET)
            self.assertIsNone(main.stage.sequence_notice)
            self._step(1, pico2d.SDLK_SPACE)
            self._step(1)
        self.assertEqual(main.stage.sequence_notice, "순서가 틀렸습니다")
        self._step(round(main.stage.SEQUENCE_NOTICE_SECONDS * 60))
        self.assertIsNone(main.stage.sequence_notice)

    def test_stage5_echo_cannot_enter_a_sequence_input(self) -> None:
        main.load_stage(5)
        stage = main.stage
        x, y = main.stage_map.position_for_tile(stage.sequence_tiles[0])
        echo = Clone(Recording((InputFrame(frozenset(), True),)),
                     x, y - Clone.SPRITE_FOOT_OFFSET, main.camera.world_width,
                     main.camera.world_height, stage.intersects_solid)
        stage.clones.append(echo)
        self._step(20)
        self.assertTrue(echo.is_interacting)
        self.assertEqual(stage.sequence.entered, ())
        self.assertFalse(stage.active_switches)
        self.assertFalse(stage.wall.is_open)

    def test_stage5_desks_open_distinct_documents_and_pause_gameplay(self) -> None:
        main.load_stage(5)
        stage = main.stage

        def move_near(tile: tuple[int, int]) -> None:
            x, y = main.stage_map.position_for_tile(tile)
            main.player.move_to(x, y - 25 - main.player.SPRITE_FOOT_OFFSET)

        move_near((8, 15))
        self.assertIsNone(stage.nearby_desk(main.player))
        self._key(pico2d.SDLK_f)
        self.assertIsNone(stage.open_document)
        found = []
        for marker in ("?", "!", "%"):
            tile, = main.stage_map._find_tiles(marker)
            move_near(tile)
            position = main.player.x, main.player.y
            desk_position, document = stage.nearby_desk(main.player)
            self.assertEqual(desk_position, main.stage_map.position_for_tile(tile))
            self._key(pico2d.SDLK_f)
            self.assertIs(stage.open_document, document)
            self.assertIsNone(stage.nearby_desk(main.player))
            found.append(stage.open_document)
            before = stage.recorder.frame_count
            self._step(30, pico2d.SDLK_RIGHT)
            self.assertEqual((main.player.x, main.player.y), position)
            self.assertEqual(stage.recorder.frame_count, before)
            self._key(pico2d.SDLK_ESCAPE)
            self.assertIsNone(stage.open_document)
            self.assertEqual(stage.nearby_desk(main.player), (desk_position, document))
        self.assertEqual(len(set(found)), 3)
        self._step(1)
        self.assertEqual(stage.recorder.frame_count, before + 1)

    @patch.object(main, "play_awakening_warning")
    def test_stage4_echo_awakening_and_failure_reset(self, play_warning) -> None:
        main.load_stage(4)
        self._step(1)
        self._key(pico2d.SDLK_RETURN)
        self._step(14 * 60)
        play_warning.assert_called_once()
        self._step(60)
        self.assertIsNotNone(main.stage.failure_reason)
        self.assertEqual(main.player.state, PlayerState.DEAD)

        self._step(main.stage.FAILURE_DISPLAY_FRAMES)
        self.assertEqual(main.stage_number, 4)
        self.assertIsNone(main.stage.failure_reason)
        self.assertEqual(main.stage.clones, [])
        self.assertFalse(main.stage.wall.is_open)

    def test_stage3_failure_automatically_restarts_the_recording_round(self) -> None:
        main.load_stage(3)
        main.player.move_to(
            main.stage.trap.x - 40, main.stage.trap.y - main.player.SPRITE_FOOT_OFFSET
        )
        self._step(8, pico2d.SDLK_RIGHT)
        failed_stage = main.stage
        self.assertIsNotNone(failed_stage.failure_reason)
        self.assertIsNone(Hud.awakening_timer(failed_stage))
        self.assertEqual(main.player.state, PlayerState.DEAD)
        death_position = main.player.x, main.player.y
        self._step(8, pico2d.SDLK_RIGHT)
        self.assertGreater(main.player._animation_frame, 0)
        self.assertEqual((main.player.x, main.player.y), death_position)

        for _ in range(failed_stage.FAILURE_DISPLAY_FRAMES):
            main.update(1 / 60)
            if main.stage is not failed_stage:
                break

        self.assertIsNot(main.stage, failed_stage)
        self.assertEqual(main.stage_number, 3)
        self.assertEqual(main.stage.recorder.frame_count, 0)
        self.assertEqual(main.player.state, PlayerState.IDLE)
        self.assertEqual((main.player.x, main.player.y), main.stage_map.player_start_position())
        self._step(10, pico2d.SDLK_RIGHT)
        self._key(pico2d.SDLK_r)
        self.assertEqual(main.stage.recorder.frame_count, 0)
