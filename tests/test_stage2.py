import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.player import Player
from stages.stage2 import Stage2, Stage2Phase
from stages.tile_map import TileMap


class Stage2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def _player(self, stage: Stage2) -> Player:
        return Player(
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
            stage._intersects_solid,
        )

    def _tick(
        self,
        stage: Stage2,
        player: Player,
        pressed_keys: set[int],
        interacting: bool,
        frames: int = 1,
    ) -> None:
        """Advance one player input state for a number of fixed frames."""
        for _ in range(frames):
            previous_position = (player.x, player.y)
            player.apply_input(pressed_keys, interacting, 1 / 60)
            stage.record_frame(
                pressed_keys,
                interacting,
                moved=(player.x, player.y) != previous_position,
            )
            stage.update(player, 1 / 60)

    def _move_to_tile(
        self,
        stage: Stage2,
        player: Player,
        tile: tuple[int, int],
        interacting: bool = False,
        max_steps: int = 500,
    ) -> None:
        """Walk horizontally then vertically to put the feet on a tile center."""
        target_x, target_y = self.tile_map.position_for_tile(tile)
        target_y -= player.SPRITE_FOOT_OFFSET
        steps = 0
        while player.x != target_x:
            pressed = {
                pico2d.SDLK_RIGHT if target_x > player.x else pico2d.SDLK_LEFT
            }
            self._tick(stage, player, pressed, interacting)
            steps += 1
            if steps > max_steps:
                self.fail("path to target tile was blocked")
        while player.y != target_y:
            pressed = {
                pico2d.SDLK_UP if target_y > player.y else pico2d.SDLK_DOWN
            }
            self._tick(stage, player, pressed, interacting)
            steps += 1
            if steps > max_steps:
                self.fail("path to target tile was blocked")

    def _wait_for_door(self, stage: Stage2, player: Player) -> None:
        for _ in range(300):
            stage.update(player, 1 / 60)
            if stage.door_open:
                return
        self.fail("clone did not open the door")

    def test_stage2_uses_stage2_tileset_and_interaction_tiles(self) -> None:
        self.assertEqual(self.tile_map.stage_tileset_path.name, "stage2_tileset.png")
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.SWITCH)), 1)
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.DOOR)), 1)

    def test_vertical_door_uses_the_vertical_frames(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        closed = self.tile_map._tile_index(
            column, row, self.tile_map.DOOR, False, False, False, False
        )
        opened = self.tile_map._tile_index(
            column, row, self.tile_map.DOOR, False, False, True, False
        )

        self.assertEqual(closed, self.tile_map.DOOR_CLOSED_VERTICAL)
        self.assertEqual(opened, self.tile_map.DOOR_OPEN_VERTICAL)

    def test_walls_next_to_the_door_keep_their_images_when_it_opens(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        for neighbor_row in (row - 1, row + 1):
            closed_wall = self.tile_map._tile_index(
                column, neighbor_row, self.tile_map.WALL, False, False, False, False
            )
            opened_wall = self.tile_map._tile_index(
                column, neighbor_row, self.tile_map.WALL, False, False, True, False
            )
            self.assertEqual(closed_wall, opened_wall)

    def test_door_separates_the_exit_from_the_start_area(self) -> None:
        start = self.tile_map.position_for_tile(self.tile_map.player_start)
        door = self.tile_map.position_for_tile(
            self.tile_map._find_tiles(self.tile_map.DOOR)[0]
        )
        exit = self.tile_map.position_for_tile(self.tile_map.exit_position)

        self.assertLess(start[0], door[0])
        self.assertLess(door[0], exit[0])
        self.assertTrue(self.tile_map.is_wall_at(15, 1))
        self.assertTrue(self.tile_map.is_wall_at(15, 22))
        self.assertTrue(self.tile_map.is_solid_at(door[0], door[1]))

    def test_player_interaction_controls_the_door(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        switch_x, switch_y = self.tile_map.position_for_tile(stage.switch_position)
        player.move_to(switch_x, switch_y - player.SPRITE_FOOT_OFFSET)

        stage.update(player)
        self.assertFalse(stage.door_open)

        player.is_interacting = True
        stage.update(player)
        self.assertTrue(stage.door_open)
        self.assertFalse(self.tile_map.is_solid_at(620, 460, stage.door_open))

        player.move_to(*self.tile_map.player_start_position())
        stage.update(player)
        self.assertFalse(stage.door_open)

    def test_stage2_key_and_exit_flow(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        player.move_to(*self.tile_map.position_for_tile(self.tile_map.key_position))

        stage.update(player)
        self.assertTrue(stage.has_key)
        x, _ = self.tile_map.position_for_tile(self.tile_map.exit_position)
        player.move_to(x, self.tile_map.exit_bounds[2] - player.SPRITE_FOOT_OFFSET)
        stage.update(player, self.tile_map.EXIT_OPEN_SECONDS)

        self.assertTrue(stage.is_complete)

    def test_switch_active_requires_interaction_near_switch(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        player.move_to(*self.tile_map.position_for_tile(stage.switch_position))

        self.assertFalse(stage.switch_active_for(player))
        player.is_interacting = True

        self.assertTrue(stage.switch_active_for(player))

    def test_key_alone_cannot_reach_the_exit(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)

        self._move_to_tile(stage, player, self.tile_map.key_position)
        self.assertTrue(stage.has_key)
        for _ in range(300):
            self._tick(stage, player, {pico2d.SDLK_RIGHT}, False)

        door_x, _ = self.tile_map.position_for_tile(stage.door_position)
        self.assertFalse(stage.door_open)
        self.assertFalse(stage.is_complete)
        self.assertLess(player.x, door_x)

    def test_player_cannot_hold_the_switch_and_walk_through_the_door(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._move_to_tile(stage, player, stage.switch_position)
        door_column, door_row = stage.door_position

        self._move_to_tile(
            stage,
            player,
            (door_column - 1, door_row),
            interacting=True,
        )
        self.assertFalse(stage.switch_active_for(player))
        for _ in range(120):
            self._tick(stage, player, {pico2d.SDLK_RIGHT}, True)

        door_x, _ = self.tile_map.position_for_tile(stage.door_position)
        self.assertFalse(stage.door_open)
        self.assertFalse(stage.is_complete)
        self.assertLess(player.x, door_x)

    def test_empty_recording_does_not_create_a_clone(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        player.move_to(*self.tile_map.position_for_tile(stage.switch_position))
        player.is_interacting = True

        self.assertFalse(stage.finish_recording(player))
        self.assertEqual(stage.clones, [])
        self.assertEqual(stage.phase, Stage2Phase.RECORDING)

    def test_recording_finishes_away_from_the_switch_without_space(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._tick(stage, player, {pico2d.SDLK_RIGHT}, False, 3)

        self.assertTrue(stage.finish_recording(player))
        self.assertEqual(stage.phase, Stage2Phase.REPLAY)
        clone = stage.clones[0]
        self.assertEqual(clone.recording.movement_frame_count, 3)
        self.assertFalse(clone.recording.frames[-1].interacting)
        self._tick(stage, player, set(), False, 10)
        self.assertFalse(stage.door_open)

    def test_late_switch_press_still_holds_the_switch_during_replay(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._move_to_tile(stage, player, stage.switch_position)
        self.assertFalse(stage.recorder.frames[-1].interacting)

        # Simulate Space being pressed in the same event batch as Enter.
        player.is_interacting = True
        self.assertTrue(stage.finish_recording(player))
        self.assertTrue(stage.clones[0].recording.frames[-1].interacting)

        player.move_to(*self.tile_map.player_start_position())
        self._wait_for_door(stage, player)

        self.assertTrue(stage.door_open)
        self.assertTrue(stage.switch_active_for(stage.clones[0]))

    def test_finish_recording_creates_one_clone_and_starts_replay_round(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._move_to_tile(stage, player, self.tile_map.key_position)
        self.assertTrue(stage.has_key)
        self._move_to_tile(stage, player, stage.switch_position)
        self._tick(stage, player, set(), True, 10)

        self.assertTrue(stage.finish_recording(player))

        self.assertEqual(len(stage.clones), 1)
        self.assertEqual(stage.phase, Stage2Phase.REPLAY)
        self.assertEqual(stage.round_number, 2)
        self.assertFalse(stage.has_key)
        self.assertFalse(stage.finish_recording(player))
        self.assertEqual(len(stage.clones), 1)

    def test_clone_holds_the_switch_for_the_player(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._move_to_tile(stage, player, stage.switch_position)
        self._tick(stage, player, set(), True, 10)
        self.assertTrue(stage.finish_recording(player))
        player.move_to(*self.tile_map.player_start_position())

        self._wait_for_door(stage, player)
        for _ in range(20):
            stage.update(player, 1 / 60)

        clone = stage.clones[0]
        self.assertTrue(clone.replay_finished)
        self.assertTrue(stage.switch_active_for(clone))
        self.assertFalse(stage.switch_active_for(player))
        self.assertTrue(stage.door_open)

    def test_recorded_route_clears_stage2(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)

        self._move_to_tile(stage, player, stage.switch_position)
        self._tick(stage, player, set(), True, 600)
        self.assertTrue(stage.finish_recording(player))
        player.move_to(*self.tile_map.player_start_position())

        self._wait_for_door(stage, player)
        self._move_to_tile(stage, player, self.tile_map.key_position)
        self.assertTrue(stage.has_key)
        self._tick(stage, player, {pico2d.SDLK_DOWN}, False, 3)
        self._move_to_tile(stage, player, self.tile_map.exit_position)
        self._tick(stage, player, {pico2d.SDLK_UP}, False, 20)

        self.assertTrue(stage.is_complete)
        self.assertTrue(stage.door_open)

    def test_reset_discards_clones_and_restarts_recording(self) -> None:
        stage = Stage2(self.tile_map)
        player = self._player(stage)
        self._move_to_tile(stage, player, stage.switch_position)
        self._tick(stage, player, set(), True, 1)
        self.assertTrue(stage.finish_recording(player))

        stage.reset()

        self.assertEqual(stage.clones, [])
        self.assertEqual(stage.recorder.frame_count, 0)
        self.assertEqual(stage.phase, Stage2Phase.RECORDING)
        self.assertEqual(stage.round_number, 1)
        self.assertFalse(stage.has_key)
        self.assertFalse(stage.is_complete)


if __name__ == "__main__":
    unittest.main()
