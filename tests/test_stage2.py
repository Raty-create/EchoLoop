import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))


from stages.tile_map import TileMap


class DoorTileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tile_map = TileMap.from_file(
            Path(__file__).parent / "fixtures" / "stage2_map.txt",
            40,
            TileMap.STAGE2_TILESET_PATH,
        )

    def test_stage2_uses_stage2_tileset_and_interaction_tiles(self) -> None:
        self.assertEqual(self.tile_map.stage_tileset_path.name, "stage2_tileset.png")
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.SWITCH)), 1)
        self.assertEqual(len(self.tile_map._find_tiles(self.tile_map.DOOR)), 1)

    def test_vertical_door_uses_the_vertical_frames(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        closed = self.tile_map._tile_index(
            column, row, self.tile_map.DOOR, False, False, False, False
        )
        opened = self.tile_map._tile_index(
            column, row, self.tile_map.DOOR, False, False, True, False
        )

        self.assertEqual(closed, self.tile_map.DOOR_CLOSED_VERTICAL)
        self.assertEqual(opened, self.tile_map.DOOR_OPEN_VERTICAL)

    def test_walls_next_to_the_door_keep_their_images_when_it_opens(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        for neighbor_row in (row - 1, row + 1):
            closed_wall = self.tile_map._tile_index(
                column, neighbor_row, self.tile_map.WALL, False, False, False, False
            )
            opened_wall = self.tile_map._tile_index(
                column, neighbor_row, self.tile_map.WALL, False, False, True, False
            )
            self.assertEqual(closed_wall, opened_wall)

    def test_wall_above_the_door_shows_a_lintel_front(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        for door_open in (False, True):
            above = self.tile_map._tile_index(
                column, row - 1, self.tile_map.WALL, False, False, door_open, False
            )
            below = self.tile_map._tile_index(
                column, row + 1, self.tile_map.WALL, False, False, door_open, False
            )
            self.assertEqual(above, self.tile_map.WALL_TOP_FRONT)
            self.assertEqual(below, self.tile_map.WALL_TOP)

    def test_door_rests_on_the_shadow_cast_by_the_wall_above(self) -> None:
        column, row = self.tile_map._find_tiles(self.tile_map.DOOR)[0]

        self.assertEqual(
            self.tile_map._floor_tile_index(column, row),
            self.tile_map.FLOOR_SHADOW,
        )
        self.assertIn(
            self.tile_map._floor_tile_index(column + 1, row),
            self.tile_map.FLOOR_TILES,
        )

    def test_door_separates_the_exit_from_the_start_area(self) -> None:
        start = self.tile_map.position_for_tile(self.tile_map.player_start)
        door = self.tile_map.position_for_tile(
            self.tile_map._find_tiles(self.tile_map.DOOR)[0]
        )
        exit = self.tile_map.position_for_tile(self.tile_map.exit_position)

        self.assertLess(start[0], door[0])
        self.assertLess(door[0], exit[0])
        self.assertTrue(self.tile_map.is_wall_at(15, 1))
        self.assertTrue(self.tile_map.is_wall_at(15, 22))
        self.assertTrue(self.tile_map.is_solid_at(door[0], door[1]))
