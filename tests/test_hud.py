import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.player import Player
from hud import Hud
from stages.stage1 import Stage1
from stages.stage2 import Stage2
from stages.stage3 import Stage3
from stages.tile_map import TileMap


class HudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stage1_map = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "test_map.txt",
            40,
        )
        cls.stage2_map = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )
        cls.stage3_map = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "stage3_map.txt",
            40,
            Stage3.TILESET_PATH,
        )

    def test_hud_no_longer_reserves_a_top_band(self) -> None:
        self.assertEqual(Hud.HEIGHT, 0)

    def test_stages_without_echo_timers_show_only_the_key(self) -> None:
        stage1 = Stage1(self.stage1_map)
        stage2 = Stage2(self.stage2_map)

        self.assertIsNone(Hud.awakening_timer(stage1))
        self.assertIsNone(Hud.awakening_timer(stage2))
        self.assertIsNone(Hud.next_prediction(stage2))
        self.assertEqual(Hud.key_text(stage1), "열쇠 필요")
        stage1.has_key = True
        self.assertEqual(Hud.key_text(stage1), "열쇠 획득")

    def test_stage3_recording_predicts_awakening(self) -> None:
        stage = Stage3(self.stage3_map)

        label, seconds = Hud.awakening_timer(stage)

        self.assertEqual(label, "예상 각성")
        self.assertEqual(seconds, stage.recorder.awakening_seconds)
        stage.is_complete = True
        self.assertIsNone(Hud.awakening_timer(stage))

    def test_gauge_starts_blinking_at_seven_seconds_and_speeds_up(self) -> None:
        self.assertEqual(Hud.blink_hz(7.1), 0.0)
        self.assertEqual(Hud.urgency(7.1), 0.0)
        self.assertGreater(Hud.blink_hz(7.0), 0.0)
        self.assertLess(Hud.blink_hz(7.0), Hud.blink_hz(3.0))
        self.assertLess(Hud.blink_hz(3.0), Hud.blink_hz(0.5))
        self.assertEqual(Hud.urgency(0.0), 1.0)

    def test_blink_resets_when_time_is_safe_again(self) -> None:
        hud = Hud()
        hud._advance_blink(5.0)
        hud._blink_clock -= 0.05
        self.assertLess(hud._advance_blink(5.0), 1.0)
        self.assertEqual(hud._advance_blink(10.0), 0.0)
        self.assertEqual(hud._blink_phase, 0.0)


if __name__ == "__main__":
    unittest.main()
