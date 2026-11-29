import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from stages.stage1 import Stage1
from stages.tile_map import TileMap


class Stage1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "test_map.txt",
            40,
        )

    def test_key_unlocks_exit(self) -> None:
        stage = Stage1(self.tile_map)
        player = Player(*self.tile_map.position_for_tile(self.tile_map.key_position), 800, 600)

        stage.update(player)

        self.assertTrue(stage.has_key)
        self.assertFalse(stage.is_complete)

    def test_key_collects_when_the_footprint_touches_its_edge_or_corner(self) -> None:
        key_x, key_y = self.tile_map.position_for_tile(self.tile_map.key_position)
        half_size = self.tile_map.INTERACTION_HALF_SIZE
        reach = half_size + Player.COLLISION_WIDTH / 2
        for height in (0, half_size + Player.COLLISION_HEIGHT / 2):
            with self.subTest(height=height):
                stage = Stage1(self.tile_map)
                player_y = key_y - Player.SPRITE_FOOT_OFFSET + height
                player = Player(key_x + reach + 1, player_y, 800, 600)

                stage.update(player)
                self.assertFalse(stage.has_key)
                player.move_to(key_x + reach, player_y)
                stage.update(player)
                self.assertTrue(stage.has_key)

    def test_exit_requires_key(self) -> None:
        stage = Stage1(self.tile_map)
        player = Player(*self.tile_map.position_for_tile(self.tile_map.exit_position), 800, 600)

        stage.update(player)

        self.assertFalse(stage.has_key)
        self.assertFalse(stage.is_complete)

    def test_exit_completes_stage_after_key(self) -> None:
        stage = Stage1(self.tile_map)
        player = Player(*self.tile_map.position_for_tile(self.tile_map.key_position), 800, 600)
        stage.update(player)
        x, _ = self.tile_map.position_for_tile(self.tile_map.exit_position)
        threshold = self.tile_map.exit_bounds[2]
        player.move_to(x, threshold - player.SPRITE_FOOT_OFFSET)

        stage.update(player, self.tile_map.EXIT_OPEN_SECONDS)

        self.assertTrue(stage.is_complete)

    def test_stage1_map_has_no_switch_or_door(self) -> None:
        self.assertNotIn(self.tile_map.SWITCH, "".join(self.tile_map.rows))
        self.assertNotIn(self.tile_map.DOOR, "".join(self.tile_map.rows))


if __name__ == "__main__":
    unittest.main()
