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
        player.x, player.y = self.tile_map.position_for_tile(self.tile_map.exit_position)

        stage.update(player)

        self.assertTrue(stage.is_complete)

    def test_switch_opens_door_only_while_interacting(self) -> None:
        stage = Stage1(self.tile_map)
        player = Player(
            *self.tile_map.position_for_tile(stage.switch_position),
            800,
            600,
            lambda x, y: self.tile_map.is_solid_at(x, y, stage.door_open),
        )

        stage.update(player)
        self.assertFalse(stage.door_open)
        player.is_interacting = True
        stage.update(player)
        self.assertTrue(stage.door_open)
        self.assertFalse(self.tile_map.is_solid_at(580, 260, stage.door_open))


if __name__ == "__main__":
    unittest.main()
