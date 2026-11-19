import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from point_light import Occluder, PointLight, projected_shadow


class PointLightTests(unittest.TestCase):
    def test_height_changes_the_length_of_the_projected_shadow(self) -> None:
        box = (-3, 3, -28, -20)
        low = projected_shadow(0, 0, 64, Occluder(box, 16))
        high = projected_shadow(0, 0, 64, Occluder(box, 32))
        self.assertAlmostEqual(min(y for _, y in low), -28 * (4 / 3))
        self.assertEqual(min(y for _, y in high), -56)

    def test_a_moving_caster_shades_the_opposite_side_of_the_lantern(self) -> None:
        light = PointLight(0, 0, 1, (255, 255, 255), ())
        left = light._shadow_rows((Occluder((-13, -3, -30, -24), 32),))
        right = light._shadow_rows((Occluder((3, 13, -30, -24), 32),))
        middle_row = 9
        left_half = (1 << (light.WIDTH // 2)) - 1
        self.assertNotEqual(left[1][middle_row] & left_half, 0)
        self.assertEqual(left[1][middle_row] >> (light.WIDTH // 2), 0)
        self.assertNotEqual(right[1][middle_row] >> (light.WIDTH // 2), 0)
        self.assertEqual(right[1][middle_row] & left_half, 0)
