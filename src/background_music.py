"""Looping background music for the title, each stage and the ending."""

from __future__ import annotations

from pathlib import Path

import pico2d
import pico2d.pico2d as pico2d_backend


BGM_PATH = Path(__file__).parents[1] / "bgm"
# Music volume (0-128) at 100% on the settings slider. Kept under the effects so
# cues like the awakening warning still cut through.
MUSIC_VOLUME = 64
FADE_IN_MS = 600


class BackgroundMusic:
    """Stream one looping Ogg Vorbis track at a time from the BGM directory."""

    def __init__(self, directory: Path = BGM_PATH, volume: int = MUSIC_VOLUME) -> None:
        self.directory = directory
        self.volume = volume
        self.track: str | None = None
        self._music: pico2d.Music | None = None

    def set_volume(self, percent: int) -> None:
        """Scale the music to ``percent`` of ``MUSIC_VOLUME``, applied at once."""
        self.volume = round(MUSIC_VOLUME * percent / 100)
        if pico2d_backend.audio_on:
            pico2d_backend.Mix_VolumeMusic(self.volume)

    def play(self, track: str) -> None:
        """Start ``track`` looping, unless it is already the current track."""
        if track == self.track:
            return
        self.track = track
        if not pico2d_backend.audio_on:
            return
        path = self.directory / f"{track}.ogg"
        if not path.is_file():
            pico2d_backend.Mix_HaltMusic()
            self._music = None
            return
        previous = self._music
        try:
            self._music = pico2d.load_music(str(path))
        except OSError:
            # The mixer may be unusable (no output device, mixer not opened yet);
            # play on in silence rather than stop the game.
            pico2d_backend.Mix_HaltMusic()
            self._music = None
            return
        pico2d_backend.Mix_VolumeMusic(self.volume)
        # Fading in also halts whatever was still playing or fading out.
        pico2d_backend.Mix_FadeInMusic(self._music.music, -1, FADE_IN_MS)
        del previous

    def fade_out(self, seconds: float) -> None:
        """Fade the current track out, e.g. alongside a scene fade."""
        if self.track is None:
            return
        self.track = None
        if pico2d_backend.audio_on:
            pico2d_backend.Mix_FadeOutMusic(max(1, round(seconds * 1000)))

    def stop(self) -> None:
        """Halt and release the current track."""
        self.track = None
        if pico2d_backend.audio_on:
            pico2d_backend.Mix_HaltMusic()
        self._music = None


def track_for(scene: int | str) -> str:
    """Return the track name for a stage number, ``"title"`` or ``"ending"``."""
    return f"stage{scene}" if isinstance(scene, int) else scene
