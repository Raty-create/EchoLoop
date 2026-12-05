import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d

import main
from entities.player import Player
from stages.journals import JOURNAL_HEADER, JOURNALS
from stages.stage1 import Stage1
from stages.tile_map import TileMap


class JournalTests(unittest.TestCase):
    def setUp(self) -> None:
        maps = patch.object(main, "STAGES_PATH", Path(main.__file__).parent / "stages")
        maps.start()
        self.addCleanup(maps.stop)
        self.addCleanup(main.load_stage, 1)

    def _key(self, key: int) -> None:
        event = SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=key)
        with patch.object(pico2d, "get_events", return_value=[event]):
            self.assertTrue(main.handle_events())

    @staticmethod
    def _text_width(line: str) -> float:
        """Approximate width in Hangul glyphs; Latin letters, digits and spaces are about half."""
        return sum(1 if "\uac00" <= char <= "\ud7a3" else 0.5 for char in line)

    def test_every_stage_has_its_own_journal_page(self) -> None:
        self.assertEqual(set(JOURNALS), set(main.STAGES))
        for number, (stage_type, _, _) in main.STAGES.items():
            with self.subTest(stage=number):
                journal = stage_type.JOURNAL
                self.assertIs(journal, JOURNALS[number])
                self.assertEqual(journal.header, JOURNAL_HEADER)
                # The paper fits the 800x600 view without shrinking its text much.
                self.assertLessEqual(len(journal.lines), 10)
                for line in journal.lines:
                    self.assertLessEqual(self._text_width(line), 24, line)
        self.assertEqual(len({journal.title for journal in JOURNALS.values()}), len(JOURNALS))

    def test_each_campaign_map_puts_one_journal_desk_beside_the_start(self) -> None:
        for number, (_, map_name, _) in main.STAGES.items():
            with self.subTest(stage=number):
                tile_map = TileMap.from_file(main.STAGES_PATH / map_name, main.TILE_SIZE)
                desk, = tile_map._find_tiles(tile_map.JOURNAL_DESK)
                start = tile_map.player_start
                self.assertLessEqual(max(abs(desk[0] - start[0]), abs(desk[1] - start[1])), 3)
                self.assertTrue(tile_map.is_solid_at(*tile_map.position_for_tile(desk)))

    def test_f_reads_the_journal_near_the_start_and_pauses_play(self) -> None:
        for number in main.STAGES:
            with self.subTest(stage=number):
                main.load_stage(number)
                stage = main.stage
                desk, = main.stage_map._find_tiles(main.stage_map.JOURNAL_DESK)
                x, y = main.stage_map.position_for_tile(desk)
                main.player.move_to(x, y - 25 - main.player.SPRITE_FOOT_OFFSET)
                position = main.player.x, main.player.y
                self.assertEqual(stage.nearby_desk(main.player), ((x, y), JOURNALS[number]))
                self._key(pico2d.SDLK_f)
                self.assertIs(stage.open_document, JOURNALS[number])
                for _ in range(30):
                    main.update(1 / 60)
                self.assertEqual((main.player.x, main.player.y), position)
                self._key(pico2d.SDLK_f)
                self.assertIsNone(stage.open_document)

    def test_journal_desk_is_out_of_reach_from_far_away(self) -> None:
        tile_map = TileMap.from_file(main.STAGES_PATH / "test_map.txt", main.TILE_SIZE)
        stage = Stage1(tile_map)
        key_x, key_y = tile_map.position_for_tile(tile_map.key_position)
        self.assertIsNone(stage.nearby_desk(Player(key_x, key_y, 800, 600)))

    def test_maps_without_a_journal_desk_have_no_desks(self) -> None:
        fixtures = Path(__file__).with_name("fixtures")
        stage = Stage1(TileMap.from_file(fixtures / "test_map.txt", main.TILE_SIZE))
        self.assertEqual(stage._desks, {})

    def test_a_second_journal_desk_is_rejected(self) -> None:
        rows = (Path(__file__).with_name("fixtures") / "test_map.txt").read_text(encoding="utf-8").splitlines()
        rows[1] = "#JJ" + rows[1][3:]
        with self.assertRaises(ValueError):
            Stage1(TileMap(rows, main.TILE_SIZE))


if __name__ == "__main__":
    unittest.main()
