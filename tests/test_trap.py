import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from camera import Camera
from entities.player import Player
from entities.trap import Trap
from perspective import PerspectiveView


class TrapTests(unittest.TestCase):
    def test_uses_foot_contact_and_leaves_room_to_go_around(self) -> None:
        trap = Trap(100, 100, 40)
        player = Player(100, 148, 200, 200)

        self.assertFalse(trap.touches(player))
        player.move_to(100, 134)
        self.assertTrue(trap.touches(player))
        player.move_to(131, 108)
        self.assertFalse(trap.touches(player))

    def test_draw_projects_a_spike_housing_and_nine_spikes(self) -> None:
        view = PerspectiveView(Camera(440, 320, 1280, 960), 120, 108)
        with patch("lab_depth.draw_surface") as housing, patch("entities.trap.draw_surface") as surface:
            Trap(100, 140, 40).draw(view)
        self.assertGreaterEqual(housing.call_count, 3)
        self.assertEqual(surface.call_count, 18)
