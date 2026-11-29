"""Wall-mounted exit doors with separate moving leaves and interior light."""

from __future__ import annotations

from math import sin
from pathlib import Path

import pico2d
import pico2d.pico2d as sdl

from lab_depth import LabModel
from light_texture import soft_glow_texture
from perspective import PerspectiveView
from surface_geometry import draw_surface


EXIT_ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_wall_exits.png"
Region = tuple[int, int, int, int]
# SDL source rectangles use a bottom-left origin. Each aperture contains both leaves.
EXIT_REGIONS: tuple[tuple[Region, Region, int], ...] = (
    ((72, 578, 410, 388), (172, 593, 214, 274), 54),
    ((557, 578, 431, 391), (658, 593, 229, 273), 54),
    ((1048, 576, 443, 398), (1157, 596, 230, 271), 55),
    ((57, 74, 430, 422), (159, 89, 230, 281), 55),
    ((545, 74, 451, 429), (650, 87, 243, 282), 56),
    ((1034, 60, 464, 450), (1156, 89, 227, 282), 59),
)
EXIT_COLORS = (
    (151, 232, 200), (230, 170, 154), (124, 221, 232),
    (235, 205, 137), (242, 182, 132), (168, 154, 247),
)
EXIT_THRESHOLD_LIFT = 7
EXIT_FRAME_HALF_WIDTH = 29
EXIT_OPENING_HALF_WIDTH = 17
EXIT_JAMB_FRONT = -2
EXIT_JAMB_BACK = 17
EXIT_LEAF_FRONT = 7
EXIT_LEAF_BACK = 11


def exit_light_strength(elapsed: float) -> float:
    """Fade the light in gently after the leaves start travelling."""
    fraction = max(0.0, min(1.0, (elapsed - 0.04) / 0.74))
    return fraction * fraction * (3 - 2 * fraction)


class ExitArt:
    def __init__(self, style: int, tile_size: int) -> None:
        self._atlas = pico2d.load_image(str(EXIT_ATLAS_PATH))
        self._frame, self._aperture, height = EXIT_REGIONS[style]
        self._color = EXIT_COLORS[style]
        self._scale = height * tile_size / (40 * self._frame[3])
        self._tile_scale = tile_size / 40
        self._glow: pico2d.Image | None = None
        self._raised_glow: pico2d.Image | None = None

    def draw(
        self, x: float, threshold_y: float, open_fraction: float, elapsed: float,
    ) -> None:
        scale = self._scale
        frame_x, frame_y, frame_width, frame_height = self._frame
        width, height = frame_width * scale, frame_height * scale
        self._atlas.clip_draw(*self._frame, x, threshold_y + height / 2, width, height)
        if open_fraction == 0:
            return

        inner_x, inner_y, inner_width, inner_height = self._aperture
        left = x - width / 2 + (inner_x - frame_x) * scale
        bottom = threshold_y + (inner_y - frame_y) * scale
        self._draw_interior(left, bottom, inner_width * scale, inner_height * scale, elapsed)

        # Each cut edge is covered by the jamb as the leaf slips behind it.
        eased = 1 - (1 - open_fraction) ** 2
        middle = inner_width // 2
        left_cut = round(middle * eased)
        right_cut = round((inner_width - middle) * eased)
        self._draw_leaf(inner_x + left_cut, middle - left_cut, left, bottom)
        right_width = inner_width - middle - right_cut
        self._draw_leaf(inner_x + middle, right_width,
                        left + (inner_width - right_width) * scale, bottom)

    def draw_raised(
        self, x: float, threshold_y: float, open_fraction: float, elapsed: float,
        view: PerspectiveView,
    ) -> None:
        """Draw the frame, recess and moving leaves as separate solid volumes."""
        model = LabModel(x, threshold_y, self._tile_scale, view)
        block, panel = model.block, model.panel
        crown = tuple(round((material * 3 + accent) / 4)
                      for material, accent in zip((157, 179, 160), self._color))
        outer = crown, (112, 134, 128), (84, 105, 105)
        trim = (198, 211, 187), (142, 164, 151), (101, 126, 121)
        block(-EXIT_FRAME_HALF_WIDTH, -5, EXIT_FRAME_HALF_WIDTH, EXIT_JAMB_BACK, 0, 3, *trim)
        panel(-19, 19, 3, 49, 17, (16, 26, 32))
        glow_strength = exit_light_strength(elapsed)
        if glow_strength:
            if self._raised_glow is None:
                self._raised_glow = soft_glow_texture(falloff=1.7)
            glow = self._raised_glow
            pulse = 0.76 + 0.12 * sin(elapsed * 3.1)
            center = 1.3 * sin(elapsed * 2.2)
            draw_surface(model.front_face(center - 16, center + 16, 4, 46, 16), self._color,
                         round(255 * glow_strength * pulse), glow, (0, 0, glow.w, glow.h))

        source_x, source_y, source_width, source_height = self._aperture
        left_width = source_width // 2
        right_width = source_width - left_width
        eased = 1 - (1 - open_fraction) ** 2
        for left_leaf, width in ((True, left_width), (False, right_width)):
            exposed = width - round(width * eased)
            if exposed == 0:
                continue
            half_width = EXIT_OPENING_HALF_WIDTH
            span = half_width * exposed / width
            left, right = (-half_width, -half_width + span) if left_leaf else (half_width - span, half_width)
            inset = width - exposed if left_leaf else left_width
            block(left, EXIT_LEAF_FRONT, right, EXIT_LEAF_BACK, 3, 46, *outer)
            draw_surface(model.front_face(left, right, 3, 46, EXIT_LEAF_FRONT), (238, 249, 232),
                         image=self._atlas, region=(source_x + inset, source_y, exposed, source_height))

        for left, right in ((-EXIT_FRAME_HALF_WIDTH, -EXIT_OPENING_HALF_WIDTH),
                            (EXIT_OPENING_HALF_WIDTH, EXIT_FRAME_HALF_WIDTH)):
            block(left, 0, right, EXIT_JAMB_BACK, 3, 47, *outer)
            block(left + 1, EXIT_JAMB_FRONT, right - 1, 3, 3, 47, *trim)
        block(-29, 0, 29, 17, 46, 54, *outer)
        block(-28, -2, 28, 4, 50, 54, *trim)
        panel(-8, 8, 48, 50, 0, (72, 97, 87))
        indicator = (129, 224, 177) if open_fraction else (218, 171, 88)
        panel(-4, 4, 48, 50, 0, indicator)

    def _draw_interior(self, left: float, bottom: float, width: float, height: float, elapsed: float) -> None:
        x0, x1 = round(left), round(left + width) - 1
        y0, y1 = round(bottom), round(bottom + height) - 1
        pico2d.draw_rectangle(x0, y0, x1, y1, 13, 19, 27, filled=True)
        pico2d.draw_rectangle(x0, y0, x1, round(bottom + height * 0.22), 24, 31, 38, filled=True)
        strength = exit_light_strength(elapsed)
        if strength == 0:
            return
        if self._glow is None:
            self._glow = soft_glow_texture(falloff=1.7)
            sdl.SDL_SetTextureColorMod(self._glow.texture, *self._color)
        wave = sin(elapsed * 2.2)
        ripple = sin(elapsed * 3.1 + 0.8)
        self._glow.opacify(strength * (0.74 + ripple * 0.10))
        self._glow.draw(left + width * (0.5 + wave * 0.045), bottom + height * 0.52,
                        width * 0.90, height * 0.90)
        self._glow.opacify(strength * (0.43 + wave * 0.07))
        self._glow.draw(left + width * (0.5 - wave * 0.06), bottom + height * (0.27 + ripple * 0.03),
                        width * 0.82, height * 0.45)

    def _draw_leaf(self, source_x: int, width: int, left: float, bottom: float) -> None:
        if width == 0:
            return
        _, source_y, _, source_height = self._aperture
        draw_width, draw_height = width * self._scale, source_height * self._scale
        if draw_width >= 1:
            self._atlas.clip_draw(
                source_x, source_y, width, source_height,
                left + draw_width / 2, bottom + draw_height / 2, draw_width, draw_height,
            )
