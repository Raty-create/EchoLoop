import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import Clone, CloneState
from camera import Camera
from entities.player import Player, PlayerDirection, PlayerState
from perspective import PerspectiveView
from stages.tile_map import TileMap
from systems.chase_navigation import ChaseNavigation
from systems.input_recorder import InputFrame, Recording


class CloneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def _clone(self, recording: Recording) -> Clone:
        return Clone(
            recording,
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
            self.tile_map.intersects_solid,
        )

    def tearDown(self) -> None:
        Player.release_sprite_sheet()

    def test_clone_replays_the_same_path_as_the_player(self) -> None:
        frames = tuple(
            InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True)
            for _ in range(60)
        )
        recording = Recording(frames)
        clone = self._clone(recording)
        player = Player(
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
            self.tile_map.intersects_solid,
        )

        for frame in recording.frames:
            player.apply_input(frame.pressed_keys, frame.interacting, 1 / 60)
            clone.update(1 / 60)
            self.assertEqual(clone._sprite_source_rect(), player._sprite_source_rect())

        self.assertEqual((clone.x, clone.y), (player.x, player.y))
        self.assertEqual(clone.direction, player.direction)
        self.assertTrue(clone.replay_finished)

    def test_clone_stops_moving_after_playback(self) -> None:
        recording = Recording(
            (InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True),)
        )
        clone = self._clone(recording)
        clone.update(1 / 60)
        stopped_x = clone.x

        clone.update(1 / 60)
        clone.update(1 / 60)

        self.assertEqual(clone.x, stopped_x)

    def test_clone_keeps_the_final_interaction_after_playback(self) -> None:
        recording = Recording((InputFrame(frozenset(), True, False),))
        clone = self._clone(recording)

        clone.update(1 / 60)
        clone.update(1 / 60)

        self.assertTrue(clone.is_interacting)
        self.assertTrue(clone.replay_finished)

    def test_stationary_echo_shows_the_player_plate_press_animation(self) -> None:
        clone = self._clone(Recording((InputFrame(frozenset(), True, False),)))
        poses = []
        for _ in range(24):
            clone.update(1 / 60)
            self.assertIs(clone._animation_state, PlayerState.INTERACT)
            poses.append(clone._animation_frame)
        count = Player.STATE_FRAME_COUNTS[PlayerState.INTERACT]
        self.assertEqual(list(dict.fromkeys(poses)), list(range(count)))
        self.assertEqual(poses[-1], count - 1)

    def test_removed_clone_stops_replaying(self) -> None:
        recording = Recording(
            (InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True),)
        )
        clone = self._clone(recording)
        start_x = clone.x

        clone.remove()
        clone.update(1 / 60)

        self.assertEqual(clone.clone_state, CloneState.REMOVED)
        self.assertEqual(clone.x, start_x)

    @patch.object(Player, "draw")
    def test_dead_clone_keeps_its_facing_and_fades_before_removal(self, draw) -> None:
        clone = self._clone(Recording((InputFrame(frozenset({pico2d.SDLK_RIGHT}), True),)))
        clone.clone_state = CloneState.CHASE
        clone.direction = PlayerDirection.UP_LEFT
        clone.is_interacting = True
        start = clone.x, clone.y
        target = Player(clone.x + 100, clone.y, 1280, 960)
        clone.set_dead()
        self.assertIs(clone.clone_state, CloneState.DEAD)
        self.assertIs(clone.state, PlayerState.DEAD)
        self.assertFalse(clone.is_interacting)
        clone.draw()
        self.assertEqual(draw.call_args.kwargs["tint"], Clone.CHASE_TINT)
        self.assertEqual(draw.call_args.kwargs["alpha"], Clone.CHASE_ALPHA)

        clone.update(4 / Player.FALL_FPS, target)
        clone.set_dead()
        self.assertEqual(clone._animation_frame, 4)
        self.assertIs(clone.direction, PlayerDirection.UP_LEFT)
        self.assertEqual((clone.x, clone.y), start)
        self.assertEqual(clone.replay_frame, 0)

        clone.update(Clone.DEATH_POSE_SECONDS - 4 / Player.FALL_FPS + Clone.DEATH_FADE_SECONDS / 2, target)
        self.assertEqual(clone._animation_frame, Player.STATE_FRAME_COUNTS[PlayerState.DEAD] - 1)
        clone.draw()
        self.assertEqual(draw.call_args.kwargs["alpha"], round(Clone.CHASE_ALPHA / 2))
        self.assertAlmostEqual(draw.call_args.kwargs["shadow_visibility"], 0.5)
        clone.update(Clone.DEATH_FADE_SECONDS / 2, target)
        self.assertIs(clone.clone_state, CloneState.REMOVED)
        draw.reset_mock()
        clone.draw()
        draw.assert_not_called()

    def test_awakened_clone_stops_replay_and_chases_at_seventy_percent_speed(self) -> None:
        idle = InputFrame(frozenset(), True, False)
        moving = InputFrame(frozenset({pico2d.SDLK_RIGHT}), False, True)
        clone = self._clone(Recording((idle,) * 900 + (moving,) * 60))
        target = Player(clone.x + 100, clone.y, 1280, 960)
        step = 1 / 60

        for _ in range(779):
            clone.update(step, target)
        self.assertEqual(clone.clone_state, CloneState.REPLAY)
        clone.update(step, target)
        self.assertEqual(clone.clone_state, CloneState.WARNING)
        self.assertTrue(clone.is_interacting)
        self.assertEqual(clone.remaining_awakening_seconds, 1.0)

        for _ in range(60):
            clone.update(step, target)
        self.assertEqual(clone.clone_state, CloneState.CHASE)
        self.assertFalse(clone.is_interacting)
        x = clone.x
        clone.update(step, target)
        self.assertAlmostEqual(clone.x - x, Player.SPEED * 0.7 * step)
        self.assertEqual(clone.replay_frame, 840)

    def test_cooperation_echo_stays_blue_after_its_awakening_delay(self) -> None:
        clone = self._clone(Recording((InputFrame(frozenset(), True),)))
        for _ in range(1000):
            clone.update(1 / 60)

        self.assertEqual(clone.clone_state, CloneState.REPLAY)
        self.assertTrue(clone.is_interacting)

    def test_awakened_clone_goes_around_a_wall_and_reaches_the_player(self) -> None:
        def wall(bounds):
            left, right, bottom, top = bounds
            return left < 140 and right > 100 and bottom < 120 and top > 0

        clone = Clone(Recording(()), 40, 64, 240, 220, wall)
        clone.clone_state = CloneState.CHASE
        target = Player(200, 64, 240, 220)
        highest = 0.0
        for _ in range(200):
            clone.update(1 / 60, target)
            self.assertFalse(wall(clone.collision_bounds))
            highest = max(highest, clone.collision_bounds[2])

        self.assertGreaterEqual(highest, 120)
        self.assertAlmostEqual(clone.x, target.x)
        self.assertAlmostEqual(clone.y, target.y)

    def test_chase_restarts_when_a_sealed_passage_opens(self) -> None:
        closed = True

        def barrier(bounds):
            left, right, bottom, top = bounds
            return left < 140 and right > 100 and (closed or bottom < 80 or top > 120)

        clone = Clone(Recording(()), 40, 124, 240, 220, barrier)
        clone.clone_state = CloneState.CHASE
        target = Player(200, 124, 240, 220)
        for _ in range(24):
            clone.update(1 / 60, target)
        self.assertEqual((clone.x, clone.y), (40, 124))

        closed = False
        for _ in range(70):
            clone.update(1 / 60, target)
        self.assertAlmostEqual(clone.x, target.x)
        self.assertAlmostEqual(clone.y, target.y)

    def test_astar_does_not_use_a_spike_trap_as_a_shortcut(self) -> None:
        def wall(bounds):
            left, right, bottom, top = bounds
            return left < 140 and right > 100 and bottom < 120 and top > 0

        trap = (88, 152, 148, 172)
        navigation = ChaseNavigation(240, 220, 20, (28, 16), wall, (trap,))
        start, goal = (40, 40), (200, 40)
        path = navigation.route(start, goal)
        self.assertTrue(path)
        self.assertGreater(max(y for _, y in path), trap[3])
        for source, destination in zip([start, *path], path):
            self.assertTrue(navigation.segment_clear(source, destination, avoid_hazards=True))

        clone = Clone(Recording(()), 40, 184, 240, 220, wall, chase_hazards=(trap,))
        clone.clone_state = CloneState.CHASE
        target = Player(200, 184, 240, 220)
        for _ in range(40):
            clone.update(1 / 60, target)
            if clone.overlaps(trap):
                break
        self.assertTrue(clone.overlaps(trap))

    @patch("entities.player.sdl.SDL_SetTextureAlphaMod")
    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.player.pico2d.load_image")
    def test_flat_draw_uses_one_atlas_and_restores_the_player_colors(self, load_image, tint, opacity) -> None:
        clone = self._clone(Recording(()))
        player = Player(clone.x, clone.y, 1280, 960)
        sheet, echo_shadow, player_shadow = Mock(), Mock(), Mock()
        load_image.side_effect = [sheet, echo_shadow, player_shadow]
        clone._elapsed_frames = clone._awakening_frame - 6
        for state, color, alpha in (
            (CloneState.REPLAY, Clone.REPLAY_TINT, Clone.REPLAY_ALPHA),
            (CloneState.WARNING, Clone.REPLAY_TINT, Clone.WARNING_ALPHA),
            (CloneState.CHASE, Clone.CHASE_TINT, Clone.CHASE_ALPHA),
        ):
            clone.clone_state = state
            clone.draw()
            self.assertEqual(tint.call_args_list[-2:], [
                call(sheet.texture, *color), call(sheet.texture, 255, 255, 255),
            ])
            self.assertEqual(opacity.call_args_list[-2:], [
                call(sheet.texture, alpha), call(sheet.texture, 255),
            ])
            self.assertEqual(sheet.clip_composite_draw.call_args.args[:4], player._sprite_source_rect())

        player.draw()
        self.assertEqual(load_image.call_args_list, [
            call(str(Player.SPRITE_SHEET_PATH)), call(str(Player.SHADOW_PATH)), call(str(Player.SHADOW_PATH)),
        ])
        self.assertEqual(opacity.call_count, 6)

        clone.remove()
        clone.draw()
        self.assertEqual(echo_shadow.clip_draw.call_count, 3)
        self.assertEqual(sheet.clip_composite_draw.call_count, 4)

    @patch("perspective.draw_surface")
    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.player.pico2d.load_image")
    def test_perspective_draw_tints_the_shared_sprite_quad(self, load_image, _tint, draw_surface) -> None:
        clone = self._clone(Recording(()))
        camera = Camera(440, 320, 1280, 960)
        camera.follow(clone.x, clone.y)
        view = PerspectiveView(camera, 120, 108)
        clone.clone_state = CloneState.CHASE
        clone.draw(view)
        self.assertEqual(draw_surface.call_args.args[1:], (Clone.CHASE_TINT, Clone.CHASE_ALPHA))
        self.assertIs(draw_surface.call_args.kwargs["image"], load_image.return_value)
        self.assertEqual(draw_surface.call_args.kwargs["region"], clone._sprite_source_rect())
        load_image.return_value.clip_composite_draw.assert_not_called()

    @patch("entities.player.sdl.SDL_SetTextureAlphaMod")
    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.player.pico2d.load_image")
    def test_all_eight_directions_keep_the_clone_anchored_to_its_shadow(self, load_image, _tint, _opacity) -> None:
        clone = self._clone(Recording(()))
        camera = Camera(440, 320, 1280, 960)
        camera.follow(clone.x, clone.y)
        ground = clone._screen_ground(camera)
        frames = set()
        for direction in PlayerDirection:
            clone.direction = direction
            clone.draw(camera)
            image = load_image.return_value
            frames.add(image.clip_composite_draw.call_args.args[:4])
            self.assertEqual(image.clip_draw.call_args.args[4:], (*ground, 36, 12))
            self.assertEqual(image.clip_composite_draw.call_args.args[6:], (
                ground[0], ground[1] + 26, 64, 64,
            ))
        self.assertEqual(len(frames), 8)


if __name__ == "__main__":
    unittest.main()
