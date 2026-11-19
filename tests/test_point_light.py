import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from point_light import Occluder, PointLight, projected_shadow
from shadow_shapes import ActorShadow
from vent_fan import fan_angle, rotating_fan_shadow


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
        center = light.CENTER_SAMPLE
        self.assertNotEqual(left[center][middle_row] & left_half, 0)
        self.assertEqual(left[center][middle_row] >> (light.WIDTH // 2), 0)
        self.assertNotEqual(right[center][middle_row] >> (light.WIDTH // 2), 0)
        self.assertEqual(right[center][middle_row] & left_half, 0)

    def test_lens_projection_spreads_head_edges_more_than_boot_contacts(self) -> None:
        actor = ActorShadow(0, -30, 1, (0, 0))
        left = actor.shadow_polygons(-7.5, 0, 64)
        right = actor.shadow_polygons(7.5, 0, 64)
        head_spread = abs(left[0][5][0] - right[0][5][0])
        foot_spread = abs(left[2][0][0] - right[2][0][0])
        self.assertGreater(head_spread, foot_spread + 8)

    def test_fan_rotation_changes_mask_without_moving_its_mount(self) -> None:
        light = PointLight(0, 0, 1, (255, 255, 255), (), lens_radius=3)
        still = rotating_fan_shadow(0, 0, 1, fan_angle(0, 0))
        turned = rotating_fan_shadow(0, 0, 1, fan_angle(0.22, 0))
        self.assertEqual(still.bounds, turned.bounds)
        self.assertNotEqual(light._sample_coverage((still,)), light._sample_coverage((turned,)))

    def test_walk_cycle_changes_the_legs_below_a_stable_head_and_body(self) -> None:
        standing = ActorShadow(0, -30, 1, (0, 0)).shadow_polygons(0, 0, 64)
        walking = ActorShadow(0, -30, 1, (4, 0)).shadow_polygons(0, 0, 64)
        self.assertEqual(standing[:2], walking[:2])
        self.assertNotEqual(standing[2:], walking[2:])
