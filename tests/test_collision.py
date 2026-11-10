import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from stages.tile_map import TileMap


class CollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stage = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "test_map.txt",
            40,
        )

    def test_map_has_wall_and_floor_queries(self) -> None:
        self.assertTrue(self.stage.is_wall_at(0, 0))
        self.assertFalse(self.stage.is_wall_at(1, 1))
        self.assertTrue(self.stage.is_solid_at(-1, 260))

    def test_player_cannot_enter_wall(self) -> None:
        player = Player(220, 420, 800, 600, self.stage.is_solid_at)
        player.handle_key_event(768, 1073741904)
        player.update(1.0)
        self.assertEqual(player.x, 220)

    def test_player_can_move_on_floor(self) -> None:
        player = Player(*self.stage.player_start_position(), 800, 600, self.stage.is_solid_at)
        start_x = player.x
        player.handle_key_event(768, 1073741904)
        player.update(1 / 60)
        self.assertLess(player.x, start_x)


if __name__ == "__main__":
    unittest.main()
