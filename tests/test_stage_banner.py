import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from stage_banner import StageBanner


class StageBannerTests(unittest.TestCase):
    def test_banner_is_hidden_until_a_stage_is_shown(self) -> None:
        banner = StageBanner()

        self.assertFalse(banner.active)
        self.assertIsNone(banner.text)
        self.assertEqual(banner.opacity, 0.0)

    def test_banner_names_the_stage_and_holds_at_full_opacity(self) -> None:
        banner = StageBanner()
        banner.show(3)

        self.assertEqual(banner.text, "STAGE 3")
        banner.update(StageBanner.HOLD_SECONDS - 0.01)
        self.assertEqual(banner.opacity, 1.0)
        self.assertEqual(banner.rise, 0.0)

    def test_banner_fades_out_gradually_then_disappears(self) -> None:
        banner = StageBanner()
        banner.show(2)
        banner.update(StageBanner.HOLD_SECONDS)

        previous = banner.opacity
        steps = round(StageBanner.FADE_SECONDS * 60)
        for _ in range(steps - 1):
            banner.update(1 / 60)
            self.assertLess(banner.opacity, previous)
            self.assertGreater(banner.opacity, 0.0)
            previous = banner.opacity
        self.assertGreater(banner.rise, 0.0)
        banner.update(1 / 60)

        self.assertFalse(banner.active)
        self.assertEqual(banner.opacity, 0.0)

    def test_showing_again_restarts_the_banner(self) -> None:
        banner = StageBanner()
        banner.show(1, (10, 20, 30))
        banner.update(StageBanner.HOLD_SECONDS + 0.5)
        banner.show(2)

        self.assertEqual(banner.text, "STAGE 2")
        self.assertEqual(banner.opacity, 1.0)
        self.assertEqual(banner.accent, (10, 20, 30))


if __name__ == "__main__":
    unittest.main()
