import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.player import Player, PlayerDirection, PlayerState
from stages.tile_map import TileMap


class CollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stage = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "test_map.txt",
            40,
        )

    def test_map_has_wall_and_floor_queries(self) -> None:
        self.assertEqual((self.stage.width, self.stage.height), (32, 24))
        self.assertEqual(self.stage.player_start_position(), (380.0, 480.0))
        self.assertEqual(self.stage.TILESET_PATH.name, "stage1_tileset.png")
        self.assertEqual(self.stage.STAGE2_TILESET_PATH.name, "stage2_tileset.png")
        self.assertEqual(self.stage.OBJECT_TILESET_PATH.name, "object.png")
        self.assertEqual(self.stage.TILESET_COLUMNS, 6)
        self.assertEqual(self.stage.OBJECT_TILESET_COLUMNS, 11)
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
        player = Player(220, 420, 800, 600, self.stage.is_solid_at)
        player.handle_key_event(768, 1073741904)
        player.update(1.0)
        self.assertEqual(player.x, 220)

    def test_collision_size_matches_rendered_character_size(self) -> None:
        self.assertEqual(Player.COLLISION_WIDTH, 32)
        self.assertEqual(Player.COLLISION_HEIGHT, 24)
        self.assertLess(Player.COLLISION_WIDTH, Player.RENDER_SIZE)
        self.assertEqual(Player.COLLISION_VERTICAL_OFFSET, -8)

    def test_collision_bounds_are_aligned_with_character_feet(self) -> None:
        player = Player(200, 300, 800, 600)

        self.assertEqual(player._collision_bounds(player.x, player.y), (184, 216, 280, 304))

    def test_player_can_move_on_floor(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600, self.stage.is_solid_at)
        start_x = player.x
        player.handle_key_event(768, 1073741904)
        player.update(1 / 60)
        self.assertLess(player.x, start_x)

    def test_apply_input_uses_the_same_movement_rules(self) -> None:
        start_x, start_y = self.stage.player_start_position()
        player = Player(start_x, start_y, 800, 600, self.stage.is_solid_at)
        replay = Player(start_x, start_y, 800, 600, self.stage.is_solid_at)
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

    def test_idle_uses_first_frame(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)

        player.update(2.0)

        self.assertEqual(player.state, PlayerState.IDLE)
        self.assertEqual(player._animation_frame, 0)

    def test_move_cycles_six_frames(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.handle_key_event(768, 1073741903)

        player.update(0.125)

        self.assertEqual(player.state, PlayerState.MOVE)
        self.assertEqual(player._animation_frame, 1)

    def test_player_sheet_uses_eight_directions_and_four_states(self) -> None:
        self.assertEqual(
            Player.SPRITE_SHEET_PATH.name, "EchoLoop_character_sheet.png"
        )
        self.assertEqual(len(Player.DIRECTION_ROWS), 8)
        self.assertEqual(Player.DIRECTION_ROWS[PlayerDirection.UP], 0)
        self.assertEqual(Player.DIRECTION_ROWS[PlayerDirection.RIGHT], 2)
        self.assertEqual(Player.DIRECTION_ROWS[PlayerDirection.DOWN], 4)
        self.assertEqual(Player.DIRECTION_ROWS[PlayerDirection.LEFT], 6)
        self.assertEqual(Player.STATE_ROW_RANGES[PlayerState.IDLE], (0, 7))
        self.assertEqual(Player.STATE_ROW_RANGES[PlayerState.MOVE], (7, 8))
        self.assertEqual(Player.STATE_ROW_RANGES[PlayerState.INTERACT], (15, 8))
        self.assertEqual(Player.STATE_ROW_RANGES[PlayerState.DEAD], (23, 8))
        self.assertEqual(Player.STATE_FRAME_COUNTS[PlayerState.IDLE], 1)
        self.assertEqual(Player.STATE_FRAME_COUNTS[PlayerState.MOVE], 8)
        self.assertEqual(Player.SPRITE_WIDTH, 256)
        self.assertEqual(Player.SPRITE_HEIGHT, 256)
        self.assertEqual(Player.SPRITE_SHEET_HEIGHT, 8172)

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

    def test_sprite_cells_use_state_separators(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.direction = PlayerDirection.RIGHT

        expected_rects = {
            PlayerState.IDLE: (113, 7404, 105, 250),
            PlayerState.MOVE: (96, 5580, 125, 256),
            PlayerState.INTERACT: (83, 3445, 110, 246),
            PlayerState.DEAD: (0, 1372, 256, 256),
        }
        for state, expected_rect in expected_rects.items():
            player.state = state
            source_left, source_bottom, source_width, source_height = (
                player._sprite_source_rect()
            )
            self.assertEqual(
                (source_left, source_bottom, source_width, source_height),
                expected_rect,
            )

    def test_move_target_directions_use_measured_frame_bounds(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.state = PlayerState.MOVE
        player.direction = PlayerDirection.DOWN_RIGHT
        player._animation_frame = 0

        self.assertEqual(player._sprite_source_rect(), (78, 5306, 148, 260))

        player.direction = PlayerDirection.UP
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (92, 6084, 146, 263))

        player.direction = PlayerDirection.UP_RIGHT
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (86, 5829, 154, 255))

        player.direction = PlayerDirection.RIGHT
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (96, 5580, 125, 256))

        player.direction = PlayerDirection.DOWN_RIGHT
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (78, 5306, 148, 260))

        player.direction = PlayerDirection.DOWN
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (85, 5034, 149, 266))

        player.direction = PlayerDirection.LEFT
        player._animation_frame = 0
        self.assertEqual(player._sprite_source_rect(), (84, 4482, 131, 270))

        player.direction = PlayerDirection.UP_LEFT
        player._animation_frame = 7
        self.assertEqual(player._sprite_source_rect(), (53 + 7 * 256, 4228, 143, 254))

    def test_move_frames_share_a_horizontal_floor_baseline(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.state = PlayerState.MOVE
        player.direction = PlayerDirection.LEFT

        centers = []
        for frame in (0, 2, 7):
            player._animation_frame = frame
            source_left, source_bottom, source_width, source_height = (
                player._sprite_source_rect()
            )
            frame_bounds = player._sprite_frame_bounds(6, frame)
            destination_x, destination_y, destination_width, destination_height = (
                player._sprite_destination_rect(
                    100,
                    200,
                    frame_bounds,
                    source_width,
                    source_height,
                )
            )
            centers.append(
                (
                    destination_x,
                    destination_y + destination_height / 2,
                    destination_width,
                    destination_height,
                )
            )

        self.assertEqual(
            centers,
            [
                (100, 224.0, 23.288888888888888, 48),
                (100, 224.0, 23.82089552238806, 48),
                (100, 224.0, 23.822222222222223, 48),
            ],
        )

    def test_idle_and_move_frames_share_render_height(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.direction = PlayerDirection.RIGHT

        heights = []
        for state in (PlayerState.IDLE, PlayerState.MOVE):
            player.state = state
            player._animation_frame = 0
            source = player._sprite_source_rect()
            direction_row = Player.DIRECTION_ROWS[player.direction]
            bounds = player._sprite_frame_bounds(direction_row, 0)
            _, _, _, destination_height = player._sprite_destination_rect(
                100,
                200,
                bounds,
                source[2],
                source[3],
            )
            heights.append(destination_height)

        self.assertEqual(heights, [Player.RENDER_SIZE, Player.RENDER_SIZE])

    def test_idle_uses_available_left_direction_rows(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.state = PlayerState.IDLE

        player.direction = PlayerDirection.LEFT
        self.assertEqual(player._direction_row(), 5)

        player.direction = PlayerDirection.UP_LEFT
        self.assertEqual(player._direction_row(), 6)

    def test_interact_frames_use_measured_bounds(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600)
        player.state = PlayerState.INTERACT
        player.direction = PlayerDirection.RIGHT
        player._animation_frame = 0

        self.assertEqual(player._sprite_source_rect(), (83, 3445, 110, 246))


if __name__ == "__main__":
    unittest.main()
