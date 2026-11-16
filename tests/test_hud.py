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

        status = Hud.status(2, stage)

        self.assertIn("기록 라운드 1", status.title)
        self.assertIn("어디서든 Enter로 기록 종료", status.hint)
        self.assertIn("Space로 스위치", status.hint)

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

        status = Hud.status(2, stage)

        self.assertIn("재생 라운드 2", status.title)
        self.assertIn("스위치에 도착하면", status.hint)
        stage.door_open = True
        self.assertIn("열쇠를 먼저", Hud.status(2, stage).hint)
        stage.has_key = True
        self.assertIn("열린 문을 지나 출구", Hud.status(2, stage).hint)

    def test_stage2_clear_message(self) -> None:
        stage = Stage2(self.stage2_map)
        stage.is_complete = True

        self.assertEqual(Hud.status(2, stage).title, "STAGE 2 CLEAR")

    def test_stage1_shows_key_and_exit_objective(self) -> None:
        stage = Stage1(self.stage1_map)

        status = Hud.status(1, stage)
        self.assertEqual(status.title, "STAGE 1")
        self.assertIn("열쇠", status.hint)
        stage.has_key = True
        self.assertIn("출구", Hud.status(1, stage).hint)


if __name__ == "__main__":
    unittest.main()
