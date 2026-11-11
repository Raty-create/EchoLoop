import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from camera import Camera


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


if __name__ == "__main__":
    unittest.main()
