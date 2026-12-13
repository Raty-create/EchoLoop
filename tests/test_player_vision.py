import ctypes
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d.pico2d as sdl

from camera import Camera
from light_texture import draw_world_texture
from player_vision import PlayerVision
from stages.tile_map import TileMap


class PlayerVisionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tile_map = TileMap([
            "#########",
            "#...#..E#",
            "#.P.D.K.#",
            "#...#...#",
            "#########",
        ], 40)
        self.vision = PlayerVision(self.tile_map)
        self.player = self.tile_map.position_for_tile((2, 2))
        self.key = self.tile_map.position_for_tile((6, 2))

    def test_closed_door_blocks_sight_and_remembers_the_revealed_room(self) -> None:
        self.vision.update(*self.player, False)
        self.assertTrue(self.vision.is_visible(*self.player))
        self.assertFalse(self.vision.is_visible(*self.key))
        self.assertFalse(self.vision.is_explored(*self.key))
        self.vision.update(*self.player, True)
        self.assertTrue(self.vision.is_visible(*self.key))
        self.assertTrue(self.vision.is_explored(*self.key))
        self.vision.update(*self.player, False)
        self.assertFalse(self.vision.is_visible(*self.key))
        self.assertTrue(self.vision.is_explored(*self.key))

    def test_solid_wall_cuts_off_sight_with_the_door_open(self) -> None:
        same_row = self.tile_map.position_for_tile((2, 1))
        behind_wall = self.tile_map.position_for_tile((6, 1))
        self.vision.update(*same_row, True)
        self.assertFalse(self.vision.is_visible(*behind_wall))

    def test_feather_adds_intermediate_shades_without_exposing_unseen_tiles(self) -> None:
        self.vision.update(*self.player, False)
        column, row = self.vision._cell(*self.key)
        index = (row * self.vision._width + column) * 4 + 3
        self.assertEqual(self.vision._pixels[index], 255)
        shades = set(self.vision._pixels[3::4])
        self.assertIn(0, shades)
        self.assertGreaterEqual(len(shades - {0, 255}), 3)

    def test_straight_sight_edge_uses_an_inward_hermite_ramp(self) -> None:
        vision = self.vision
        edge = vision._width // 2
        row = vision._height // 2
        vision._seen = vision._visible = [(1 << edge) - 1] * vision._height
        vision._update_shading()
        vision._advance_fades(255)
        edge_index = (row * vision._width + edge) * 4 + 3

        self.assertEqual(vision._pixels[edge_index], 255)
        alphas = [vision._pixels[edge_index - 4 * step] for step in range(1, 6)]
        self.assertEqual(alphas, [244, 174, 81, 11, 0])

    def test_sight_and_memory_bands_with_the_same_opacity_both_fade(self) -> None:
        vision = PlayerVision(TileMap(["#######", "#P.K.E#", "#######"], 40))
        row = vision._height // 2
        visible = (1 << 25) - 1
        remembered = ((1 << 20) - 1) << 40
        vision._visible = [visible] * vision._height
        vision._seen = [visible | remembered] * vision._height
        vision._update_shading()
        vision._advance_fades(255)
        pixels = (row * vision._width) * 4 + 3
        self.assertEqual(vision._pixels[pixels + 24 * 4], 248)
        self.assertEqual(vision._pixels[pixels + 59 * 4], 248)
        self.assertEqual(vision._pixels[pixels + 60 * 4], 255)

    def test_upload_crops_changed_columns_and_rows_and_keeps_the_buffer_pitch(self) -> None:
        vision = self.vision
        vision._texture = Mock()
        vision._fading = {(2, 0): 1 << 11, (4, 158): 1 << 17}
        vision._advance_fades(255)
        view = Camera(200, 120, vision._world_width, vision._world_height)
        with (
            patch.object(sdl, "renderer", None, create=True),
            patch.object(sdl, "SDL_UpdateTexture", return_value=0) as upload,
            patch("player_vision.draw_world_texture"),
        ):
            vision.draw(view)
            vision.draw(view)
        upload.assert_called_once()
        _, rect_pointer, pixels, pitch = upload.call_args.args
        rect = ctypes.cast(rect_pointer, ctypes.POINTER(sdl.SDL_Rect)).contents
        self.assertEqual((rect.x, rect.y, rect.w, rect.h), (11, 2, 7, 3))
        self.assertEqual(pitch, vision._width * 4)
        self.assertEqual(pixels.value, ctypes.addressof(vision._buffer) + 2 * pitch + 11 * 4)

    def test_draw_crops_to_the_camera_without_moving_the_world_texture(self) -> None:
        view = Camera(200, 120, 1200, 900)
        view.x, view.y = 400, 300
        image = Mock(w=400, h=300)
        with (
            patch.object(sdl, "renderer", None, create=True),
            patch.object(sdl, "canvas_height", 120, create=True),
            patch.object(sdl, "SDL_RenderCopyF") as copy,
        ):
            draw_world_texture(image, view, 1200, 900)
        copy.assert_called_once()
        _, texture, source, dest = copy.call_args.args
        self.assertIs(texture, image.texture)
        self.assertEqual((source.x, source.y, source.w, source.h), (132, 159, 69, 42))
        self.assertEqual((dest.x, dest.y, dest.w, dest.h), (-4, -3, 207, 126))

    def test_retracting_wall_reveals_passage_without_moving_the_player(self) -> None:
        tile_map = TileMap([
            "#########",
            "#...#..E#",
            "#.P.M.K.#",
            "#...#...#",
            "#########",
        ], 40)
        vision = PlayerVision(tile_map)
        player = tile_map.position_for_tile((2, 2))
        key = tile_map.position_for_tile(tile_map.key_position)
        vision.update(*player, False)
        self.assertFalse(vision.is_visible(*key))
        vision.update(*player, False, barriers=())
        self.assertTrue(vision.is_visible(*key))
        vision.update(*player, False, barriers=(tile_map.bounds_for_tile((4, 2)),))
        self.assertFalse(vision.is_visible(*key))
        self.assertTrue(vision.is_explored(*key))
