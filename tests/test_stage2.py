import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from stages.stage2 import Stage2
from stages.tile_map import TileMap


class Stage2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def test_stage2_uses_stage2_tileset_and_interaction_tiles(self) -> None:
        self.assertEqual(self.tile_map.stage_tileset_path.name, "stage2_tileset.png")
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.SWITCH)), 1)
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.DOOR)), 1)

    def test_switch_state_controls_door(self) -> None:
        stage = Stage2(self.tile_map)
        player = Player(
            *self.tile_map.player_start_position(),
            self.tile_map.width * 40,
            self.tile_map.height * 40,
        )

        stage.update(player)
        self.assertFalse(stage.door_open)
        stage.update(player, switch_active=True)
        self.assertTrue(stage.door_open)
        self.assertFalse(self.tile_map.is_solid_at(580, 260, stage.door_open))

    def test_stage2_key_and_exit_flow(self) -> None:
        stage = Stage2(self.tile_map)
        player = Player(
            *self.tile_map.position_for_tile(self.tile_map.key_position),
            800,
            600,
        )

        stage.update(player)
        self.assertTrue(stage.has_key)
        player.x, player.y = self.tile_map.position_for_tile(self.tile_map.exit_position)
        stage.update(player)

        self.assertTrue(stage.is_complete)

    def test_switch_active_requires_interaction_near_switch(self) -> None:
        stage = Stage2(self.tile_map)
        player = Player(
            *self.tile_map.position_for_tile(stage.switch_position),
            800,
            600,
        )

        self.assertFalse(stage.switch_active_for(player))
        player.is_interacting = True

        self.assertTrue(stage.switch_active_for(player))


if __name__ == "__main__":
    unittest.main()
