"""Draw a readable F keycap for nearby interactions."""

import pico2d


def draw_f_keycap(x: float, y: float, *, ready: bool = True) -> None:
    x, y = round(x), round(y)
    face = (247, 228, 178) if ready else (145, 159, 168)
    bevel = (178, 137, 93) if ready else (98, 113, 124)
    ink = (46, 36, 37) if ready else (38, 47, 56)
    pico2d.draw_rectangle(x - 10, y - 11, x + 10, y + 9, 25, 25, 33, filled=True)
    pico2d.draw_rectangle(x - 8, y - 8, x + 8, y + 8, *face, filled=True)
    pico2d.draw_rectangle(x - 7, y - 7, x + 7, y - 6, *bevel, filled=True)
    pico2d.draw_rectangle(x - 3, y - 4, x - 2, y + 5, *ink, filled=True)
    pico2d.draw_rectangle(x - 2, y + 4, x + 4, y + 5, *ink, filled=True)
    pico2d.draw_rectangle(x - 2, y, x + 2, y + 1, *ink, filled=True)
