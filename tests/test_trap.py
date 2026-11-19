import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from entities.trap import Trap
from stages.tile_map import TileMap


class TrapTests(unittest.TestCase):
    def test_uses_foot_contact_and_leaves_room_to_go_around(self) -> None:
        trap = Trap(100, 100, 40)
        player = Player(100, 148, 200, 200)

        self.assertFalse(trap.touches(player))
        player.move_to(100, 134)
        self.assertTrue(trap.touches(player))
        player.move_to(131, 108)
        self.assertFalse(trap.touches(player))

    @patch("entities.trap.pico2d.load_image")
    def test_draw_selects_the_spike_cell_from_the_object_sheet(self, load_image) -> None:
        Trap(100, 140, 40).draw()

        load_image.assert_called_once_with(str(TileMap.OBJECT_TILESET_PATH))
        load_image.return_value.clip_draw.assert_called_once_with(
            1144, 68, 246, 244, 100, 140, 30, 30
        )
