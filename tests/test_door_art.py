import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from door_art import DoorArt
from world_layer import WorldLayer


class DoorArtTests(unittest.TestCase):
    def test_full_shutter_stays_visible_when_parked(self) -> None:
        atlas = Mock()
        with patch("door_art.pico2d.load_image", return_value=atlas), patch("door_art.pico2d.draw_rectangle"):
            artwork = DoorArt(40)
            for horizontal, region, travel in (
                (True, artwork.HORIZONTAL_SHUTTER, (38, 0)),
                (False, artwork.VERTICAL_SHUTTER, (0, 40)),
            ):
                with self.subTest(horizontal=horizontal):
                    poses = []
                    for fraction in (0.0, 0.5, 1.0):
                        atlas.reset_mock()
                        layer = WorldLayer()
                        artwork.draw(100, 100, 100, horizontal=horizontal,
                                     open_fraction=fraction, layer=layer)
                        layer.draw()
                        poses.append(next(call.args[4:] for call in atlas.clip_draw.call_args_list
                                          if call.args[:4] == region))

                    x, y, width, height = poses[0]
                    for pose, fraction in zip(poses[1:], (0.5, 1.0)):
                        self.assertEqual(pose, (x + travel[0] * fraction, y + travel[1] * fraction,
                                                width, height))
