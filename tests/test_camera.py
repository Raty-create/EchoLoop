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

    def test_logical_viewport_matches_display_aspect_ratio(self) -> None:
        self.assertEqual(logical_viewport_for_display(1920, 1080), (1067, 600))
        self.assertEqual(logical_viewport_for_display(2560, 1440), (1067, 600))

    def test_logical_viewport_rejects_invalid_display_size(self) -> None:
        with self.assertRaises(ValueError):
            logical_viewport_for_display(0, 1080)


if __name__ == "__main__":
    unittest.main()
