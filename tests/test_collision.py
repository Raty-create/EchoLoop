import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.player import Player, PlayerDirection, PlayerState
from stages.tile_map import TileMap


class CollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stage = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "test_map.txt",
            40,
        )

    def test_map_has_wall_and_floor_queries(self) -> None:
        self.assertEqual((self.stage.width, self.stage.height), (32, 24))
        self.assertEqual(self.stage.player_start_position(), (380.0, 480.0))
        self.assertEqual(self.stage.TILESET_PATH.name, "stage1_tileset.png")
        self.assertEqual(self.stage.STAGE2_TILESET_PATH.name, "stage2_tileset.png")
        self.assertEqual(self.stage.OBJECT_TILESET_PATH.name, "lab_bunker_objects.png")
        self.assertEqual(self.stage.TILESET_COLUMNS, 6)
        self.assertEqual(self.stage.KEY_FRAMES, (4, 5, 6))
        self.assertEqual(self.stage.SWITCH_OFF, 7)
        self.assertEqual(self.stage.SWITCH_ON, 8)
        self.assertEqual(self.stage.DOOR_CLOSED_HORIZONTAL, 0)
        self.assertEqual(self.stage.DOOR_OPEN_HORIZONTAL, 1)
        self.assertEqual(self.stage.DOOR_CLOSED_VERTICAL, 2)
        self.assertEqual(self.stage.DOOR_OPEN_VERTICAL, 3)
        self.assertEqual(self.stage.EXIT_OFF, 9)
        self.assertEqual(self.stage.EXIT_ON, 10)
        self.assertEqual(self.stage.WALL_TOP, 4)
        self.assertEqual(self.stage.WALL_TOP_FRONT, 5)
        self.assertTrue(self.stage.is_wall_at(0, 0))
        self.assertFalse(self.stage.is_wall_at(1, 1))
        self.assertTrue(self.stage.is_solid_at(-1, 260))

    def test_equipment_and_liquid_stay_solid_when_a_door_opens(self) -> None:
        stage = TileMap(["#########", "#POo~DKE#", "#########"], 40)
        for column in (2, 3, 4):
            self.assertTrue(stage.intersects_solid(stage.bounds_for_tile((column, 1)), door_open=True))
        self.assertFalse(stage.intersects_solid(stage.bounds_for_tile((5, 1)), door_open=True))

    def test_tileset_selects_state_and_surface_tiles(self) -> None:
        floor_index = self.stage._tile_index(1, 3, self.stage.FLOOR, False, False, False, False)
        shadow_index = self.stage._tile_index(1, 1, self.stage.FLOOR, False, False, False, False)
        top_wall_index = self.stage._tile_index(
            1, 0, self.stage.WALL, False, False, False, False
        )
        side_wall_index = self.stage._tile_index(
            0, 1, self.stage.WALL, False, False, False, False
        )
        bottom_left_corner_index = self.stage._tile_index(
            0, self.stage.height - 1, self.stage.WALL, False, False, False, False
        )
        bottom_right_corner_index = self.stage._tile_index(
            self.stage.width - 1,
            self.stage.height - 1,
            self.stage.WALL,
            False,
            False,
            False,
            False,
        )
        self.assertIn(floor_index, self.stage.FLOOR_TILES)
        self.assertEqual(shadow_index, self.stage.FLOOR_SHADOW)
        self.assertEqual(top_wall_index, self.stage.WALL_TOP_FRONT)
        self.assertEqual(side_wall_index, self.stage.WALL_TOP)
        self.assertEqual(bottom_left_corner_index, self.stage.WALL_TOP)
        self.assertEqual(bottom_right_corner_index, self.stage.WALL_TOP)
        self.assertEqual(
            self.stage._tile_index(7, 4, self.stage.WALL, False, False, False, False),
            self.stage.WALL_TOP,
        )
        self.assertEqual(
            self.stage._tile_index(13, 4, self.stage.WALL, False, False, False, False),
            self.stage.WALL_TOP,
        )
        self.assertEqual(
            self.stage._tile_index(8, 4, self.stage.WALL, False, False, False, False),
            self.stage.WALL_TOP_FRONT,
        )
        self.assertEqual(
            self.stage._tile_index(7, 5, self.stage.WALL, False, False, False, False),
            self.stage.WALL_TOP,
        )
        self.assertEqual(
            self.stage._tile_index(7, 8, self.stage.WALL, False, False, False, False),
            self.stage.WALL_TOP_FRONT,
        )
        self.assertEqual(
            self.stage._tile_index(11, 12, self.stage.SWITCH, False, False, False, True),
            self.stage.SWITCH_ON,
        )
        self.assertEqual(
            self.stage._tile_index(25, 12, self.stage.EXIT, False, True, False, False),
            self.stage.EXIT_ON,
        )
        self.assertEqual(
            self.stage._tile_index(8, 4, self.stage.DOOR, False, False, False, False),
            self.stage.DOOR_CLOSED_HORIZONTAL,
        )
        self.assertEqual(
            self.stage._tile_index(8, 4, self.stage.DOOR, False, False, True, False),
            self.stage.DOOR_OPEN_HORIZONTAL,
        )

    def test_key_animation_cycles_through_three_object_frames(self) -> None:
        initial_frame = self.stage._tile_index(
            4, 12, self.stage.KEY, False, False, False, False
        )

        self.stage.update(self.stage.KEY_ANIMATION_INTERVAL)
        second_frame = self.stage._tile_index(
            4, 12, self.stage.KEY, False, False, False, False
        )
        self.stage.update(self.stage.KEY_ANIMATION_INTERVAL)
        third_frame = self.stage._tile_index(
            4, 12, self.stage.KEY, False, False, False, False
        )
        self.stage.update(self.stage.KEY_ANIMATION_INTERVAL)
        cycled_frame = self.stage._tile_index(
            4, 12, self.stage.KEY, False, False, False, False
        )

        self.assertEqual(
            (initial_frame, second_frame, third_frame, cycled_frame),
            self.stage.KEY_FRAMES + (self.stage.KEY_FRAMES[0],),
        )

    def test_collected_key_uses_floor_without_object_overlay(self) -> None:
        self.assertTrue(self.stage._uses_object_tile(self.stage.KEY, False, False))
        self.assertFalse(self.stage._uses_object_tile(self.stage.KEY, False, True))
        self.assertIn(
            self.stage._tile_index(4, 12, self.stage.KEY, True, False, False, False),
            self.stage.FLOOR_TILES,
        )

    def test_player_cannot_enter_wall(self) -> None:
        player = Player(220, 420, 800, 600, self.stage.intersects_solid)
        player.handle_key_event(768, 1073741904)
        player.update(1.0)
        self.assertEqual(player.x, 220)

    def test_collision_size_matches_rendered_character_size(self) -> None:
        self.assertEqual(Player.COLLISION_WIDTH, 28)
        self.assertEqual(Player.COLLISION_HEIGHT, 16)
        self.assertLess(Player.COLLISION_WIDTH, Player.RENDER_SIZE)

    def test_collision_bounds_are_aligned_with_character_feet(self) -> None:
        player = Player(200, 300, 800, 600)

        self.assertEqual(player.collision_bounds, (186, 214, 268, 284))
        self.assertEqual(player._screen_ground(None), (200, 276))

    def test_player_can_move_on_floor(self) -> None:
        with patch.object(self.stage, "intersects_solid", wraps=self.stage.intersects_solid) as check:
            player = Player(*self.stage.player_start_position(), 800, 600, check)
            start_x = player.x
            player.handle_key_event(768, 1073741904)
            player.update(1 / 60)
            check.assert_called_once()
        self.assertLess(player.x, start_x)

    def test_tile_collision_does_not_probe_the_same_tile_twice_or_block_edge_contact(self) -> None:
        tile_map = TileMap(["#####", "#..K#", "#P.E#", "#####"], 40)
        with patch.object(tile_map, "is_wall_at", wraps=tile_map.is_wall_at) as check:
            self.assertFalse(tile_map.intersects_solid((132, 160, 44, 60)))
            check.assert_called_once_with(3, 1, False)
        self.assertTrue(tile_map.intersects_solid((133, 161, 44, 60)))

    def test_tile_collision_detects_walls_inside_an_aabb(self) -> None:
        tile_map = TileMap(
            ["#######", "#.....#", "#P.#KE#", "#.....#", "#######"], 40
        )
        self.assertTrue(tile_map.intersects_solid((81, 199, 41, 159)))

    def test_apply_input_uses_the_same_movement_rules(self) -> None:
        start_x, start_y = self.stage.player_start_position()
        player = Player(start_x, start_y, 800, 600, self.stage.intersects_solid)
        replay = Player(start_x, start_y, 800, 600, self.stage.intersects_solid)
        player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_UP)
        player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_RIGHT)

        player.update(1 / 60)
        replay.apply_input(
            {pico2d.SDLK_UP, pico2d.SDLK_RIGHT},
            False,
            1 / 60,
        )

        self.assertEqual((player.x, player.y), (replay.x, replay.y))
        self.assertEqual(player.direction, replay.direction)

    def test_pressed_keys_is_an_immutable_snapshot(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.handle_key_event(pico2d.SDL_KEYDOWN, pico2d.SDLK_LEFT)

        snapshot = player.pressed_keys
        player.handle_key_event(pico2d.SDL_KEYUP, pico2d.SDLK_LEFT)

        self.assertEqual(snapshot, frozenset({pico2d.SDLK_LEFT}))
        self.assertEqual(player.pressed_keys, frozenset())

    def test_move_to_restarts_at_the_given_position(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)

        player.move_to(120, 340)

        self.assertEqual((player.x, player.y), (120, 340))

    def test_player_uses_move_state_and_direction(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.handle_key_event(768, 1073741903)

        player.update(1 / 60)

        self.assertEqual(player.state, PlayerState.MOVE)
        self.assertEqual(player.direction, PlayerDirection.RIGHT)

    def test_interaction_uses_interact_state(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.is_interacting = True

        player.update(1 / 60)

        self.assertEqual(player.state, PlayerState.INTERACT)

    def test_idle_breathing_returns_to_the_start_pose(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)

        player.update(1 / Player.IDLE_FPS)
        self.assertEqual(player.state, PlayerState.IDLE)
        self.assertEqual(player._animation_frame, 1)
        player.update((Player.STATE_FRAME_COUNTS[PlayerState.IDLE] - 1) / Player.IDLE_FPS)
        self.assertEqual(player._animation_frame, 0)

    def test_stride_loops_and_keeps_its_phase_during_moving_interaction(self) -> None:
        player = Player(200, 200, 800, 600)
        player.apply_input({pico2d.SDLK_RIGHT}, False, 30 / Player.WALK_FPS)
        self.assertEqual(player._animation_frame, 30)
        player.apply_input({pico2d.SDLK_RIGHT}, True, 1 / Player.WALK_FPS)
        self.assertEqual(player.state, PlayerState.INTERACT)
        self.assertEqual(player._animation_state, PlayerState.MOVE)
        self.assertEqual(player._animation_frame, 31)
        player.apply_input({pico2d.SDLK_RIGHT}, True, 1 / Player.WALK_FPS)
        self.assertEqual(player._animation_frame, 0)

    def test_footsteps_land_on_the_walk_cycle_heel_strikes(self) -> None:
        player = Player(200, 200, 800, 600)
        steps = []
        for tick in range(1, 2 * Player.STATE_FRAME_COUNTS[PlayerState.MOVE] + 1):
            player.apply_input({pico2d.SDLK_RIGHT}, False, 1 / Player.WALK_FPS)
            if player.footstep:
                steps.append(tick)
        self.assertEqual(steps, [8, 24, 40, 56])
        player.apply_input({pico2d.SDLK_RIGHT}, False, 20 / Player.WALK_FPS)
        self.assertTrue(player.footstep)
        player.apply_input(set(), False, 1 / 60)
        self.assertFalse(player.footstep)

    def test_player_settles_into_idle_after_stopping(self) -> None:
        player = Player(200, 200, 800, 600)
        player.apply_input({pico2d.SDLK_RIGHT}, False, 16 / Player.WALK_FPS)
        position = player.x, player.y
        player.apply_input(set(), False, 1 / 60)
        self.assertEqual(player.state, PlayerState.IDLE)
        self.assertEqual(player._animation_frame, 12)
        self.assertEqual((player.x, player.y), position)
        player.update(Player.SETTLE_FRAMES / Player.SETTLE_FPS)
        self.assertEqual(player._animation_frame, 0)

    def test_stationary_foot_press_holds_and_releases(self) -> None:
        player = Player(200, 200, 800, 600)
        last = Player.STATE_FRAME_COUNTS[PlayerState.INTERACT] - 1
        player.apply_input(set(), True, 2.0)
        self.assertEqual(player._animation_frame, last)
        player.apply_input(set(), False, 1 / Player.INTERACT_FPS)
        self.assertEqual(player.state, PlayerState.IDLE)
        self.assertEqual(player._animation_state, PlayerState.INTERACT)
        self.assertEqual(player._animation_frame, last - 1)
        player.update((last - 1) / Player.INTERACT_FPS)
        player.update(1 / 60)
        self.assertEqual(player._animation_state, PlayerState.IDLE)

    def test_quick_tap_finishes_the_foot_press_after_input_is_released(self) -> None:
        player = Player(200, 200, 800, 600)
        player.apply_input(set(), True, 1 / 60)
        displayed = []
        for _ in range(60):
            player.apply_input(set(), False, 1 / 60)
            self.assertFalse(player.is_interacting)
            displayed.append(player._animation_frame)
        self.assertIn(Player.STATE_FRAME_COUNTS[PlayerState.INTERACT] - 1, displayed)
        self.assertFalse(player.pressing_plate)

    def test_diagonal_input_selects_diagonal_direction(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.handle_key_event(768, 1073741906)
        player.handle_key_event(768, 1073741903)

        player.update(1 / 60)

        self.assertEqual(player.direction, PlayerDirection.UP_RIGHT)

    def test_dead_animation_stays_on_last_frame(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.set_dead()

        player.update(2.0)

        self.assertEqual(player.state, PlayerState.DEAD)
        self.assertEqual(
            player._animation_frame,
            Player.STATE_FRAME_COUNTS[PlayerState.DEAD] - 1,
        )

    def test_sprite_crops_select_each_block_of_the_aligned_atlas(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.direction = PlayerDirection.RIGHT
        self.assertEqual(Player.SPRITE_SHEET_PATH.name, "echoloop_technician_sheet.png")
        self.assertTrue(Player.SPRITE_SHEET_PATH.is_file())

        for state, expected_first, expected_last in (
            (PlayerState.IDLE, (0, 2304, 128, 128), (896, 2304, 128, 128)),
            (PlayerState.MOVE, (0, 1664, 128, 128), (3968, 1664, 128, 128)),
            (PlayerState.INTERACT, (0, 768, 128, 128), (1408, 768, 128, 128)),
            (PlayerState.DEAD, (0, 256, 128, 128), (1920, 256, 128, 128)),
        ):
            with self.subTest(state=state):
                player._animation_state = state
                player._animation_frame = 0
                self.assertEqual(player._sprite_source_rect(), expected_first)
                player._animation_frame = Player.STATE_FRAME_COUNTS[state] - 1
                self.assertEqual(player._sprite_source_rect(), expected_last)

    def test_each_state_uses_all_eight_direction_rows(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        directions_in_sheet_order = (
            PlayerDirection.UP, PlayerDirection.UP_RIGHT, PlayerDirection.RIGHT,
            PlayerDirection.DOWN_RIGHT, PlayerDirection.DOWN, PlayerDirection.DOWN_LEFT,
            PlayerDirection.LEFT, PlayerDirection.UP_LEFT,
        )
        for state in PlayerState:
            with self.subTest(state=state):
                player._animation_state = state
                cells = []
                for direction in directions_in_sheet_order:
                    player.direction = direction
                    left, bottom, _, _ = player._sprite_source_rect()
                    cells.append((-bottom, left))
                self.assertEqual(cells, sorted(set(cells)))

    def test_multiple_frames_align_their_anchors_to_one_ground_pixel(self) -> None:
        player = Player(100.4, 200.4, 800, 600)
        player.direction = PlayerDirection.RIGHT
        ground = player._screen_ground(None)
        self.assertEqual(ground, (100, 176))

        for state, frame in (
            (PlayerState.IDLE, 0),
            (PlayerState.MOVE, 0),
            (PlayerState.MOVE, 6),
            (PlayerState.MOVE, 7),
            (PlayerState.INTERACT, 4),
            (PlayerState.DEAD, 7),
        ):
            with self.subTest(state=state, frame=frame):
                player._animation_state = state
                player._animation_frame = frame
                _, _, width, height = player._sprite_source_rect()
                x, y, scaled_width, scaled_height = player._sprite_destination_rect(
                    ground, width, height,
                )
                self.assertEqual((scaled_width, scaled_height), (64, 64))
                self.assertEqual(x - scaled_width / 2 + 32, ground[0])
                self.assertEqual(y - scaled_height / 2 + 6, ground[1])

    def test_blocked_movement_keeps_the_player_in_a_standing_pose(self) -> None:
        player = Player(100, 200, 800, 600, lambda _: True)
        player.apply_input({pico2d.SDLK_RIGHT}, False, 1 / 60)
        self.assertEqual(player.direction, PlayerDirection.RIGHT)
        self.assertEqual(player.state, PlayerState.IDLE)


if __name__ == "__main__":
    unittest.main()
