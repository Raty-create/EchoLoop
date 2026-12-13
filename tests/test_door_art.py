import sys
import unittest
from math import hypot
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from camera import Camera
from door_art import DoorArt
from perspective import PerspectiveView
from world_layer import WorldLayer


class DoorArtTests(unittest.TestCase):
    def test_leaf_swings_ninety_degrees_around_a_fixed_hinge(self) -> None:
        atlas = Mock()
        view = PerspectiveView(Camera(440, 320, 1280, 960), 120, 108)
        with patch("door_art.pico2d.load_image", return_value=atlas):
            artwork = DoorArt(40)
            for horizontal, hinge, closed, opened in (
                (True, (82, 98), (36, 0), (0, 36)),
                (False, (100, 118), (0, -36), (36, 0)),
            ):
                with (self.subTest(horizontal=horizontal),
                      patch.object(artwork, "_draw_leaf") as draw,
                      patch.object(artwork, "_draw_raised_post")):
                    poses = []
                    for fraction in (0.0, 0.5, 1.0):
                        layer = WorldLayer()
                        artwork.draw(100, 100, 100, horizontal=horizontal,
                                     open_fraction=fraction, layer=layer, view=view)
                        layer.draw()
                        x, y, dx, dy, draw_view = draw.call_args.args
                        self.assertIs(draw_view, view)
                        self.assertEqual((x, y), hinge)
                        self.assertAlmostEqual(hypot(dx, dy), artwork.LEAF_LENGTH)
                        poses.append((round(dx), round(dy)))
                    self.assertEqual((poses[0], poses[-1]), (closed, opened))
                    self.assertTrue(all(0 < abs(component) < artwork.LEAF_LENGTH
                                        for component in poses[1]))
