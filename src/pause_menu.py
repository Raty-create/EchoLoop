"""In-game pause menu that reuses the title menu's settings and quit pages."""

from __future__ import annotations

import pico2d

from systems.collision import AABB, centered_bounds
from title_menu import TitleMenu


class PauseMenu(TitleMenu):
    MAIN_LABELS = ("계속하기", "설정", "타이틀로 돌아가기", "종료")
    PRIMARY_LABELS = ("계속하기", "아니오")
    ACTIONS = {"계속하기": "resume", "타이틀로 돌아가기": "title", "예": "quit"}
    HEADING = "일시정지"

    def _main_buttons(self, width: int, height: int) -> dict[str, AABB]:
        x, y = width / 2, height / 2
        return {
            label: centered_bounds(x, y + 52 - index * 50, 96, 19)
            for index, label in enumerate(self.MAIN_LABELS)
        }

    def _escape_main_page(self, width: int, height: int) -> str | None:
        """Escape on the pause page resumes play."""
        return "resume"

    def draw(self, width: int, height: int) -> None:
        if self.page == "main":
            x, y = width / 2, height / 2
            pico2d.draw_rectangle(0, 0, width, height, 8, 7, 18, 172, filled=True)
            self._box(centered_bounds(x, y, min(150, x - 12), 152), self.PANEL, self.BORDER)
            self._draw_label(self.HEADING, x, y + 112, 1.25)
        super().draw(width, height)
