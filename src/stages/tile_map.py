"""Text-based tile map loading and rendering."""

from __future__ import annotations

from pathlib import Path

import pico2d


class TileMap:
    """A rectangular map made from wall, floor, and player-start tiles."""

    WALL = "#"
    FLOOR = "."
    PLAYER_START = "P"

    def __init__(self, rows: list[str], tile_size: int) -> None:
        if not rows or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Tile map must contain equally sized rows.")

        starts = [
            (column, row)
            for row, tiles in enumerate(rows)
            for column, tile in enumerate(tiles)
            if tile == self.PLAYER_START
        ]
        if len(starts) != 1:
            raise ValueError("Tile map must contain exactly one player start.")

        self.rows = rows
        self.tile_size = tile_size
        self.width = len(rows[0])
        self.height = len(rows)
        self.player_start = starts[0]

    @classmethod
    def from_file(cls, path: Path, tile_size: int) -> TileMap:
        """Load a tile map from a UTF-8 text file."""
        rows = path.read_text(encoding="utf-8").splitlines()
        return cls(rows, tile_size)

    def player_start_position(self) -> tuple[float, float]:
        """Return the player start in the game's bottom-left coordinate system."""
        column, row = self.player_start
        return (
            (column + 0.5) * self.tile_size,
            (self.height - row - 0.5) * self.tile_size,
        )

    def is_wall_at(self, column: int, row: int) -> bool:
        """Return whether a tile coordinate contains a wall."""
        if not 0 <= column < self.width or not 0 <= row < self.height:
            return True
        return self.rows[self.height - row - 1][column] == self.WALL

    def is_solid_at(self, x: float, y: float) -> bool:
        """Return whether a world position is inside a wall tile."""
        column = int(x // self.tile_size)
        row = int(y // self.tile_size)
        return self.is_wall_at(column, row)

    def draw(self) -> None:
        """Draw floor and wall tiles."""
        for row, tiles in enumerate(self.rows):
            y = (self.height - row - 0.5) * self.tile_size
            for column, tile in enumerate(tiles):
                x = (column + 0.5) * self.tile_size
                color = (45, 50, 65) if tile == self.WALL else (25, 30, 40)
                pico2d.draw_rectangle(
                    x - self.tile_size / 2,
                    y - self.tile_size / 2,
                    x + self.tile_size / 2,
                    y + self.tile_size / 2,
                    *color,
                    filled=True,
                )
