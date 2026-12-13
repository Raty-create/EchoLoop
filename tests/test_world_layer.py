import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from perspective import PerspectiveView
from world_layer import WorldLayer


class WorldLayerTests(unittest.TestCase):
    def test_wall_and_actors_are_ordered_by_ground_position(self) -> None:
        draws = []
        layer = WorldLayer()
        layer.add(60, draws.append, "wall")
        front = Mock(y=24, SPRITE_FOOT_OFFSET=24)
        front.draw.side_effect = lambda camera: draws.append("front")
        back = Mock(y=44, SPRITE_FOOT_OFFSET=24)
        back.draw.side_effect = lambda camera: draws.append("back")
        view = Mock(spec=PerspectiveView)
        layer.actor(front, view)
        layer.actor(back, view)
        layer.add(60, draws.append, "equipment")

        layer.draw()

        self.assertEqual(draws, ["back", "wall", "equipment", "front"])
