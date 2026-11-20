import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from camera import Camera
from main import logical_viewport_for_display
from perspective import PerspectiveProjection, PerspectiveView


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

    def test_perspective_shrinks_far_geometry_and_projects_raised_surfaces(self) -> None:
        projection = PerspectiveProjection(800, 538)
        near_width = projection.project(420, 45)[0] - projection.project(380, 45)[0]
        far_width = projection.project(420, 470)[0] - projection.project(380, 470)[0]
        self.assertGreater(near_width, 40)
        self.assertLess(far_width, 40)
        for height in (0, 60, 80):
            with self.subTest(height=height):
                ground = projection.ground_intersection(350, 320, height)
                screen = projection.project(350, 320, height)
                mapped = projection.project(*ground)
                inverse = projection.unproject_ground(*screen)
                for actual, expected in zip(mapped, screen):
                    self.assertAlmostEqual(actual, expected)
                for actual, expected in zip(inverse, ground):
                    self.assertAlmostEqual(actual, expected)

    def test_perspective_view_keeps_the_projected_frame_inside_the_world(self) -> None:
        self.camera.follow(10, 950)
        pad_x, pad_y = 128, 120
        view = PerspectiveView(self.camera, pad_x, pad_y)
        for x in (0, self.camera.viewport_width):
            for y in (0, self.camera.playfield_height):
                plane_x, plane_y = view.projection.unproject_ground(x, y)
                self.assertGreaterEqual(plane_x + view.x + pad_x, 0)
                self.assertLessEqual(plane_x + view.x + pad_x, self.camera.world_width)
                self.assertGreaterEqual(plane_y + view.y + pad_y, 0)
                self.assertLessEqual(plane_y + view.y + pad_y, self.camera.world_height)

    def test_perspective_view_frames_the_actor_inside_both_sides(self) -> None:
        for width in (800, 1067, 1420):
            self.camera.set_viewport(width, 600)
            for x, y in ((54, 48), (1226, 48), (54, 920), (1226, 920)):
                with self.subTest(width=width, x=x, y=y):
                    self.camera.follow(x, y)
                    pad_x, pad_y = 240, 120
                    view = PerspectiveView(self.camera, pad_x, pad_y, (x, y))
                    screen_x, screen_y = view.projection.project(x - view.x - pad_x,
                                                                y - view.y - pad_y)
                    self.assertGreaterEqual(screen_x, width * 0.28)
                    self.assertLessEqual(screen_x, width * 0.72)
                    self.assertGreaterEqual(screen_y, 24)
                    self.assertLessEqual(screen_y, 540)
                    if x < self.camera.world_width / 2:
                        self.assertLess(view.x + pad_x, 0)
                    else:
                        self.assertGreater(view.x + pad_x + width, self.camera.world_width)

    def test_perspective_view_preserves_normal_follow_in_the_inner_frame(self) -> None:
        self.camera.follow(640, 480)
        view = PerspectiveView(self.camera, 128, 120, (640, 480))
        self.assertEqual((view.x + 128, view.y + 120), (self.camera.x, self.camera.y))

    def test_perspective_tracking_pans_continuously_across_the_stage(self) -> None:
        camera = Camera(1067, 600, 1280, 960, top_inset=62)
        path = range(56, 1225, 4)
        for direction in (1, -1):
            with self.subTest(direction=direction):
                frames = path[::direction]
                camera.follow(frames[0], 480)
                pan = []
                for x in frames:
                    camera.track(x, 480, 1 / 60)
                    view = PerspectiveView(camera, 171, 108, (x, 456))
                    pan.append(view.x)
                steady_pan = pan[36:-12]
                advances = [direction * (end - start)
                            for start, end in zip(steady_pan, steady_pan[6:])]
                self.assertGreaterEqual(min(advances), 6)
                self.assertLessEqual(max(advances), 24)


if __name__ == "__main__":
    unittest.main()
