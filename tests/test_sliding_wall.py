import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from entities.player import Player
from entities.sliding_wall import SlidingWall


class SlidingWallTests(unittest.TestCase):
    def test_retracts_and_closes_without_clipping_an_actor(self) -> None:
        wall = SlidingWall(100, 100, 40)
        actor = Player(100, 128, 800, 600)
        self.assertTrue(wall.blocks(actor.collision_bounds))

        wall.update(0.125, True, ())
        self.assertEqual(wall.y, 120)
        self.assertFalse(wall.is_open)
        wall.update(0.125, True, ())
        self.assertTrue(wall.is_open)
        self.assertFalse(wall.blocks(actor.collision_bounds))

        wall.update(1 / 60, False, (actor,))
        wall.update(1, False, (actor,))
        self.assertFalse(wall.blocks(actor.collision_bounds))
        wall.update(1, False, ())
        self.assertEqual(wall.y, 100)
