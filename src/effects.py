"""Presentation-only screen effects: camera shake, hit-stop, flashes and particles.

Nothing here feeds back into game logic. Shake is an offset applied while
drawing, particles live in their own list with their own random generator, and
hit-stop only asks the main loop to skip whole logic ticks, which keeps
recordings and replays frame-for-frame identical.
"""

from __future__ import annotations

import math
import random

import pico2d
import pico2d.pico2d as pico2d_backend


class EffectLevel:
    """User-selectable effect strengths."""

    FULL = 1.0
    REDUCED = 0.5
    OFF = 0.0
    ORDER = (FULL, REDUCED, OFF)
    LABELS = {FULL: "켜짐", REDUCED: "줄임", OFF: "끔"}

    @classmethod
    def next(cls, level: float) -> float:
        index = cls.ORDER.index(level) if level in cls.ORDER else 0
        return cls.ORDER[(index + 1) % len(cls.ORDER)]


class Effects:
    """Own every transient screen effect and draw it on request."""

    MAX_SHAKE = 14.0
    SHAKE_FREQUENCIES = (47.0, 39.0)
    MAX_PARTICLES = 96
    PARTICLE_DRAG = 3.5
    VIGNETTE_BANDS = 8

    def __init__(self, level: float = EffectLevel.FULL, seed: int = 7) -> None:
        self.level = level
        self._random = random.Random(seed)
        self.clear()

    def clear(self) -> None:
        """Drop every running effect, e.g. when a stage loads or restarts."""
        self._time = 0.0
        self._shake = 0.0
        self._shake_decay = 0.0
        self._hitstop_frames = 0
        self._flash: tuple[tuple[int, int, int], float, float, float] | None = None
        self._vignette: tuple[tuple[int, int, int], float, float, float] | None = None
        self._pulse = 0.0
        self._pulse_target = 0.0
        self.particles: list[list] = []

    @property
    def enabled(self) -> bool:
        return self.level > 0

    # Triggers -----------------------------------------------------------

    def shake(self, strength: float, seconds: float) -> None:
        """Start or strengthen a shake; strength is 0..1 of MAX_SHAKE."""
        if not self.enabled or seconds <= 0:
            return
        strength = min(1.0, strength * self.level)
        if strength > self._shake:
            self._shake = strength
            self._shake_decay = strength / seconds

    def hit_stop(self, frames: int) -> None:
        """Skip a few whole logic ticks; halved when reduced, none when off."""
        if self.level >= EffectLevel.FULL:
            self._hitstop_frames = max(self._hitstop_frames, frames)
        elif self.level > 0:
            self._hitstop_frames = max(self._hitstop_frames, frames // 2)

    def flash(self, color: tuple[int, int, int], alpha: int, seconds: float) -> None:
        if not self.enabled or seconds <= 0:
            return
        self._flash = color, alpha * self.level, seconds, seconds

    def vignette(self, color: tuple[int, int, int], alpha: int, seconds: float) -> None:
        if not self.enabled or seconds <= 0:
            return
        self._vignette = color, alpha * self.level, seconds, seconds

    def set_warning_pulse(self, active: bool) -> None:
        """Keep a pulsing red edge while any echo is about to awaken."""
        self._pulse_target = 1.0 if active and self.enabled else 0.0

    def burst(
        self,
        x: float,
        y: float,
        colors: tuple[tuple[int, int, int], ...],
        count: int = 14,
        speed: float = 150.0,
        life: float = 0.45,
        size: float = 3.0,
    ) -> None:
        """Spray short-lived sparks from a world position."""
        if not self.enabled:
            return
        count = max(1, round(count * self.level))
        rng = self._random
        for _ in range(count):
            angle = rng.uniform(0, math.tau)
            velocity = speed * rng.uniform(0.35, 1.0)
            span = life * rng.uniform(0.6, 1.0)
            self.particles.append([
                x, y, math.cos(angle) * velocity, math.sin(angle) * velocity,
                span, span, rng.choice(colors), size * rng.uniform(0.7, 1.2),
            ])
        del self.particles[:-self.MAX_PARTICLES]

    # Simulation ----------------------------------------------------------

    def update(self, delta_time: float) -> bool:
        """Advance effects one tick; return True when game logic must hold still."""
        self._time += delta_time
        if self._shake > 0:
            self._shake = max(0.0, self._shake - self._shake_decay * delta_time)
        if self._flash is not None:
            color, alpha, remaining, total = self._flash
            remaining -= delta_time
            self._flash = (color, alpha, remaining, total) if remaining > 0 else None
        if self._vignette is not None:
            color, alpha, remaining, total = self._vignette
            remaining -= delta_time
            self._vignette = (color, alpha, remaining, total) if remaining > 0 else None
        step = delta_time * 6
        self._pulse += max(-step, min(step, self._pulse_target - self._pulse))
        if self._hitstop_frames > 0:
            self._hitstop_frames -= 1
            return True
        if self.particles:
            drag = math.exp(-self.PARTICLE_DRAG * delta_time)
            alive = []
            for particle in self.particles:
                particle[4] -= delta_time
                if particle[4] <= 0:
                    continue
                particle[2] *= drag
                particle[3] *= drag
                particle[0] += particle[2] * delta_time
                particle[1] += particle[3] * delta_time
                alive.append(particle)
            self.particles = alive
        return False

    @property
    def frozen(self) -> bool:
        return self._hitstop_frames > 0

    def shake_offset(self) -> tuple[int, int]:
        """Return the whole-pixel draw offset for this frame."""
        if self._shake <= 0:
            return 0, 0
        amplitude = self.MAX_SHAKE * self._shake * self._shake
        fx, fy = self.SHAKE_FREQUENCIES
        t = self._time
        return (round(amplitude * math.sin(t * fx) * math.cos(t * 13.0)),
                round(amplitude * math.sin(t * fy + 1.7) * math.cos(t * 11.0)))

    # Drawing -------------------------------------------------------------

    def draw_particles(self, view) -> None:
        """Draw sparks through a Camera or PerspectiveView."""
        if not self.particles:
            return
        renderer = pico2d_backend.renderer
        pico2d_backend.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            for x, y, _, _, remaining, total, color, size in self.particles:
                sx, sy = view.world_to_screen(x, y)
                fade = remaining / total
                half = max(0.5, size * (0.5 + 0.5 * fade))
                pico2d.draw_rectangle(sx - half, sy - half, sx + half, sy + half,
                                      *color, round(255 * fade), filled=True)
        finally:
            pico2d_backend.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_NONE)

    def draw_overlay(self, width: int, height: int) -> None:
        """Draw screen-space flashes, vignettes and warning pulses over the playfield."""
        layers = []
        if self._flash is not None:
            color, alpha, remaining, total = self._flash
            layers.append(("fill", color, alpha * remaining / total))
        if self._vignette is not None:
            color, alpha, remaining, total = self._vignette
            fade = remaining / total
            layers.append(("edge", color, alpha * fade * fade))
        if self._pulse > 0:
            wave = 0.55 + 0.45 * math.sin(self._time * math.tau * 3)
            layers.append(("edge", (235, 40, 52), 150 * self.level * self._pulse * wave))
        layers = [layer for layer in layers if layer[2] >= 1]
        if not layers:
            return
        renderer = pico2d_backend.renderer
        pico2d_backend.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
        try:
            for kind, color, alpha in layers:
                if kind == "fill":
                    pico2d.draw_rectangle(0, 0, width, height, *color, round(alpha), filled=True)
                else:
                    self._draw_edges(width, height, color, alpha)
        finally:
            pico2d_backend.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_NONE)

    def _draw_edges(self, width: int, height: int, color, alpha: float) -> None:
        depth = min(width, height) * 0.16
        bands = self.VIGNETTE_BANDS
        band = depth / bands
        for index in range(bands):
            # Concentric rings fade toward the centre of the screen.
            band_alpha = round(alpha * 0.42 * (1 - index / bands))
            if band_alpha <= 0:
                continue
            inset = index * band
            outer = inset + band
            pico2d.draw_rectangle(inset, inset, width - inset, outer, *color, band_alpha, filled=True)
            pico2d.draw_rectangle(inset, height - outer, width - inset, height - inset,
                                  *color, band_alpha, filled=True)
            pico2d.draw_rectangle(inset, outer, outer, height - outer, *color, band_alpha, filled=True)
            pico2d.draw_rectangle(width - outer, outer, width - inset, height - outer,
                                  *color, band_alpha, filled=True)
