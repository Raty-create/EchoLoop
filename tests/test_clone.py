import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.clone import Clone, CloneState
from camera import Camera
from entities.player import Player, PlayerDirection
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

    def test_clone_uses_blue_sheet(self) -> None:
        self.assertEqual(Clone.SPRITE_SHEET_PATH.name, "clone_blue_sheet.png")
        self.assertTrue(Clone.SPRITE_SHEET_PATH.exists())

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

    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.clone.pico2d.load_image")
    def test_stationary_echo_shows_lifted_then_planted_boot(self, load_image, _tint) -> None:
        clone = self._clone(Recording((InputFrame(frozenset(), True, False),)))
        poses = []
        for _ in range(24):
            clone.update(1 / 60)
            clone.draw()
            poses.append(load_image.return_value.clip_composite_draw.call_args.args[0] // 32)
        self.assertEqual(list(dict.fromkeys(poses)), [0, 4, 2])
        self.assertEqual(poses[-1], 2)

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

    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.clone.pico2d.load_image")
    def test_draw_uses_compact_blue_and_red_sprite_sheets(self, load_image, _tint) -> None:
        clone = self._clone(Recording(()))
        clone.draw()
        load_image.assert_any_call(str(Clone.SPRITE_SHEET_PATH))
        load_image.assert_any_call(str(Player.SHADOW_PATH))
        draw = load_image.return_value.clip_composite_draw
        self.assertEqual(draw.call_args.args[:4], (0, 96, 32, 32))
        shadow_draw = load_image.return_value.clip_draw
        ground = clone._screen_ground(None)
        self.assertEqual(shadow_draw.call_args.args[4:], (*ground, 36, 12))

        clone.clone_state = CloneState.CHASE
        clone.draw()
        load_image.assert_called_with(str(Clone.CHASE_SHEET_PATH))
        self.assertEqual(shadow_draw.call_count, 2)

        clone.remove()
        clone.draw()
        self.assertEqual(shadow_draw.call_count, 2)

    @patch("entities.player.sdl.SDL_SetTextureColorMod")
    @patch("entities.clone.pico2d.load_image")
    def test_shadow_stays_centered_when_the_clone_turns(self, load_image, _tint) -> None:
        clone = self._clone(Recording(()))
        camera = Camera(440, 320, 1280, 960)
        camera.follow(clone.x, clone.y)
        ground = clone._screen_ground(camera)
        for direction, sprite_offset in ((PlayerDirection.LEFT, 1), (PlayerDirection.RIGHT, -1)):
            clone.direction = direction
            clone.draw(camera)
            image = load_image.return_value
            self.assertEqual(image.clip_draw.call_args.args[4:], (*ground, 36, 12))
            self.assertEqual(image.clip_composite_draw.call_args.args[6:], (
                ground[0] + sprite_offset, ground[1] + 22, 48, 48,
            ))


if __name__ == "__main__":
    unittest.main()
