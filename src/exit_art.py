"""Wall-mounted exit doors with separate moving leaves and interior light."""

from __future__ import annotations

from math import sin
from pathlib import Path

import pico2d

from lab_depth import LabModel
from light_texture import soft_glow_texture
from perspective import PerspectiveView
from surface_geometry import draw_surface


EXIT_ATLAS_PATH = Path(__file__).parents[1] / "assets" / "lab_wall_exits.png"
Region = tuple[int, int, int, int]
# SDL source rectangles use a bottom-left origin. Each aperture contains both leaves.
EXIT_APERTURES: tuple[Region, ...] = (
    (172, 593, 214, 274), (658, 593, 229, 273), (1157, 596, 230, 271),
    (159, 89, 230, 281), (650, 87, 243, 282), (1156, 89, 227, 282),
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
        self._aperture = EXIT_APERTURES[style]
        self._color = EXIT_COLORS[style]
        self._tile_scale = tile_size / 40
        self._raised_glow: pico2d.Image | None = None


    def draw(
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
