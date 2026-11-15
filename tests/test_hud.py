import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

from entities.player import Player
from hud import Hud
from stages.stage1 import Stage1
from stages.stage2 import Stage2
from stages.tile_map import TileMap


class HudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.stage1_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "test_map.txt",
            40,
        )
        cls.stage2_map = TileMap.from_file(
            Path(__file__).parents[1] / "src" / "stages" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def test_stage2_recording_round_shows_enter_instruction(self) -> None:
        stage = Stage2(self.stage2_map)

        lines = Hud.status_lines(2, stage)

        self.assertIn("기록 라운드 1", lines[0][0])
        self.assertIn("Space: 스위치 누르기", lines[1][0])
        self.assertIn("Enter: 기록 종료", lines[2][0])
        self.assertEqual(lines[3][0], "분신 0/1")

    def test_stage2_replay_round_describes_the_cooperation(self) -> None:
        stage = Stage2(self.stage2_map)
        player = Player(
            *self.stage2_map.position_for_tile(stage.switch_position),
            self.stage2_map.width * 40,
            self.stage2_map.height * 40,
        )
        player.is_interacting = True
        stage.record_frame({pico2d.SDLK_RIGHT}, False, moved=True)
        stage.finish_recording(player)

        lines = Hud.status_lines(2, stage)

        self.assertIn("재생 라운드 2", lines[0][0])
        self.assertIn("스위치", lines[1][0])
        self.assertIn("분신 1/1", lines[2][0])

    def test_stage2_clear_message(self) -> None:
        stage = Stage2(self.stage2_map)
        stage.is_complete = True

        lines = Hud.status_lines(2, stage)

        self.assertEqual(lines[0][0], "STAGE 2 CLEAR")

    def test_stage1_shows_key_and_exit_objective(self) -> None:
        stage = Stage1(self.stage1_map)

        lines = Hud.status_lines(1, stage)

        self.assertIn("STAGE 1", lines[0][0])
        self.assertIn("열쇠", lines[1][0])


if __name__ == "__main__":
    unittest.main()
