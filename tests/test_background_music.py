import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pico2d.pico2d as pico2d_backend

import background_music
import main
from background_music import BGM_PATH, BackgroundMusic, track_for


class BackgroundMusicTests(unittest.TestCase):
    def test_every_scene_has_a_track_file(self) -> None:
        names = [track_for(number) for number in main.STAGES] + [track_for(main.TITLE), track_for(main.ENDING)]
        self.assertEqual(names[-2:], ["title", "ending"])
        for name in names:
            with self.subTest(name=name):
                self.assertTrue((BGM_PATH / f"{name}.ogg").is_file())

    def test_play_loops_track_and_skips_repeat_requests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "stage1.ogg").write_bytes(b"")
            music = BackgroundMusic(Path(directory), volume=50)
            loaded = MagicMock()
            with patch.object(pico2d_backend, "audio_on", True), \
                    patch.object(background_music.pico2d, "load_music", return_value=loaded) as load, \
                    patch.object(pico2d_backend, "Mix_VolumeMusic") as set_volume, \
                    patch.object(pico2d_backend, "Mix_FadeInMusic") as fade_in:
                music.play("stage1")
                music.play("stage1")
            load.assert_called_once_with(str(Path(directory) / "stage1.ogg"))
            set_volume.assert_called_once_with(50)
            fade_in.assert_called_once_with(loaded.music, -1, background_music.FADE_IN_MS)
            self.assertEqual(music.track, "stage1")

    def test_set_volume_scales_the_music_and_applies_it_at_once(self) -> None:
        music = BackgroundMusic()
        with patch.object(pico2d_backend, "audio_on", True), \
                patch.object(pico2d_backend, "Mix_VolumeMusic") as set_volume:
            music.set_volume(50)
            music.set_volume(0)
            music.set_volume(100)
        self.assertEqual([call.args for call in set_volume.call_args_list],
                         [(32,), (0,), (background_music.MUSIC_VOLUME,)])
        self.assertEqual(music.volume, background_music.MUSIC_VOLUME)

    def test_set_volume_is_kept_for_the_next_track_without_audio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "title.ogg").write_bytes(b"")
            music = BackgroundMusic(Path(directory))
            with patch.object(pico2d_backend, "audio_on", False), \
                    patch.object(pico2d_backend, "Mix_VolumeMusic") as set_volume:
                music.set_volume(25)
            set_volume.assert_not_called()
            with patch.object(pico2d_backend, "audio_on", True), \
                    patch.object(background_music.pico2d, "load_music", return_value=MagicMock()), \
                    patch.object(pico2d_backend, "Mix_VolumeMusic") as set_volume, \
                    patch.object(pico2d_backend, "Mix_FadeInMusic"):
                music.play("title")
            set_volume.assert_called_once_with(16)

    def test_missing_track_halts_music_instead_of_failing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            music = BackgroundMusic(Path(directory))
            with patch.object(pico2d_backend, "audio_on", True), \
                    patch.object(pico2d_backend, "Mix_HaltMusic") as halt:
                music.play("stage9")
            halt.assert_called_once_with()
            self.assertEqual(music.track, "stage9")

    def test_unloadable_track_plays_on_in_silence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "title.ogg").write_bytes(b"")
            music = BackgroundMusic(Path(directory))
            with patch.object(pico2d_backend, "audio_on", True), \
                    patch.object(background_music.pico2d, "load_music", side_effect=OSError), \
                    patch.object(pico2d_backend, "Mix_HaltMusic") as halt, \
                    patch.object(pico2d_backend, "Mix_FadeInMusic") as fade_in:
                music.play("title")
            halt.assert_called_once_with()
            fade_in.assert_not_called()
            self.assertEqual(music.track, "title")
            self.assertIsNone(music._music)

    def test_fade_out_clears_track_so_it_can_restart(self) -> None:
        music = BackgroundMusic()
        music.track = "title"
        with patch.object(pico2d_backend, "audio_on", True), \
                patch.object(pico2d_backend, "Mix_FadeOutMusic") as fade_out:
            music.fade_out(0.35)
            music.fade_out(0.35)
        fade_out.assert_called_once_with(350)
        self.assertIsNone(music.track)


class SceneMusicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(main.load_stage, 1)
        self.addCleanup(main._close_ending)

    def test_each_stage_switches_to_its_track(self) -> None:
        for number in main.STAGES:
            with self.subTest(stage=number):
                main.load_stage(number)
                self.assertEqual(main.music.track, f"stage{number}")

    def test_restart_keeps_the_stage_track_playing(self) -> None:
        main.load_stage(3)
        with patch.object(main.music, "play") as play, patch.object(main.music, "fade_out") as fade_out:
            main.restart_stage()
        play.assert_not_called()
        fade_out.assert_not_called()
        self.assertEqual(main.music.track, "stage3")

    def test_scene_fade_fades_out_only_when_the_track_changes(self) -> None:
        main.load_stage(2)
        with patch.object(main.music, "fade_out") as fade_out:
            main.begin_stage_fade(2)
            fade_out.assert_not_called()
            main.begin_stage_fade(3)
            fade_out.assert_called_once_with(main.SCENE_FADE_OUT_SECONDS)
        main.fade_remaining = main.fade_target = None

    def test_ending_and_title_have_their_own_tracks(self) -> None:
        main.show_ending()
        self.assertEqual(main.music.track, "ending")
        main.show_title()
        self.assertEqual(main.music.track, "title")
        main.title_screen.close()
        main.title_screen = None


if __name__ == "__main__":
    unittest.main()
