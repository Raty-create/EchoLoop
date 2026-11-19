import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from camera import Camera
from main import logical_viewport_for_display


class CameraTests(unittest.TestCase):
    def setUp(self) -> None:
        self.camera = Camera(800, 600, 1280, 960)

    def test_follow_centers_target_inside_world(self) -> None:
        self.camera.follow(640, 480)

        self.assertEqual((self.camera.x, self.camera.y), (240, 180))
        self.assertEqual(self.camera.world_to_screen(640, 480), (400, 300))

    def test_follow_clamps_to_world_edges(self) -> None:
        self.camera.follow(100, 100)
        self.assertEqual((self.camera.x, self.camera.y), (0, 0))

        self.camera.follow(1200, 900)
        self.assertEqual((self.camera.x, self.camera.y), (480, 360))

    def test_camera_tracks_within_the_playfield_below_the_hud(self) -> None:
        camera = Camera(800, 600, 1280, 960, top_inset=62)
        camera.follow(640, 480)
        self.assertEqual(camera.playfield_height, 538)
        self.assertEqual(camera.world_to_screen(640, 480), (400, 269))

        camera.follow(640, 960)
        self.assertEqual(camera.world_to_screen(640, 960)[1], camera.playfield_height)

    def test_tracking_leads_motion_reverses_and_recenters_when_stopped(self) -> None:
        camera = Camera(800, 600, 2400, 960)
        camera.follow(1000, 480)
        camera.track(1004, 480, 1 / 60)
        self.assertGreater(camera.x, 600)
        self.assertLess(camera.x, 608)
        for x in range(1008, 1121, 4):
            camera.track(x, 480, 1 / 60)
        self.assertGreater(camera.x, 1120 - 400 + 45)

        for x in range(1116, 999, -4):
            camera.track(x, 480, 1 / 60)
        self.assertLess(camera.x, 1000 - 400 - 35)
        for _ in range(90):
            camera.track(1000, 480, 1 / 60)
        self.assertEqual(camera.x, 600)

    def test_teleport_resets_look_ahead_and_clamps_to_the_edge(self) -> None:
        self.camera.follow(640, 480)
        self.camera.track(644, 480, 1 / 60)
        self.camera.track(20, 20, 1 / 60)
        self.assertEqual((self.camera.x, self.camera.y), (0, 0))
        for _ in range(20):
            self.camera.track(20, 20, 1 / 60)
        self.assertEqual((self.camera.x, self.camera.y), (0, 0))

    def test_logical_viewport_matches_display_aspect_ratio(self) -> None:
        self.assertEqual(logical_viewport_for_display(1920, 1080), (1067, 600))
        self.assertEqual(logical_viewport_for_display(2560, 1440), (1067, 600))

    def test_logical_viewport_rejects_invalid_display_size(self) -> None:
        with self.assertRaises(ValueError):
            logical_viewport_for_display(0, 1080)


if __name__ == "__main__":
    unittest.main()
