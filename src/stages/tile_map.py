"""Text-based tile map loading and rendering."""

from __future__ import annotations

from pathlib import Path

import pico2d

from camera import Camera


class TileMap:
    """A rectangular map made from walls, floors, and stage objects."""

    WALL = "#"
    FLOOR = "."
    PLAYER_START = "P"
    KEY = "K"
    EXIT = "E"
    SWITCH = "S"
    DOOR = "D"
    TILESET_PATH = Path(__file__).parents[2] / "assets" / "tileset.png"
    TILESET_COLUMNS = 9
    TILESET_TILE_SIZE = 32
    TILE_INDICES = {
        FLOOR: 0,
        WALL: 2,
        KEY: 6,
        EXIT: 5,
        SWITCH: 8,
        DOOR: 7,
    }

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

        keys = self._find_tiles(self.KEY)
        exits = self._find_tiles(self.EXIT)
        if len(keys) != 1 or len(exits) != 1:
            raise ValueError("Tile map must contain exactly one key and exit.")

        self.key_position = keys[0]
        self.exit_position = exits[0]
        self._tileset: pico2d.Image | None = None

    def _find_tiles(self, tile_type: str) -> list[tuple[int, int]]:
        return [
            (column, row)
            for row, tiles in enumerate(self.rows)
            for column, tile in enumerate(tiles)
            if tile == tile_type
        ]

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

    def is_wall_at(self, column: int, row: int, door_open: bool = False) -> bool:
        """Return whether a tile coordinate contains a wall."""
        if not 0 <= column < self.width or not 0 <= row < self.height:
            return True
        tile = self.rows[self.height - row - 1][column]
        return tile == self.WALL or (tile == self.DOOR and not door_open)

    def is_solid_at(self, x: float, y: float, door_open: bool = False) -> bool:
        """Return whether a world position is inside a wall tile."""
        column = int(x // self.tile_size)
        row = int(y // self.tile_size)
        return self.is_wall_at(column, row, door_open)

    def position_for_tile(self, tile: tuple[int, int]) -> tuple[float, float]:
        """Return the world-space center of a map tile."""
        column, row = tile
        return (
            (column + 0.5) * self.tile_size,
            (self.height - row - 0.5) * self.tile_size,
        )

    def draw(
        self,
        key_collected: bool = False,
        exit_unlocked: bool = False,
        door_open: bool = False,
        camera: Camera | None = None,
    ) -> None:
        """Draw floor and stage objects."""
        if self._tileset is None:
            self._tileset = pico2d.load_image(str(self.TILESET_PATH))

        for row, tiles in enumerate(self.rows):
            y = (self.height - row - 0.5) * self.tile_size
            for column, tile in enumerate(tiles):
                x = (column + 0.5) * self.tile_size
                if tile == self.KEY and key_collected:
                    tile = self.FLOOR
                if tile == self.DOOR and door_open:
                    tile = self.FLOOR
                if camera is None:
                    screen_x, screen_y = x, y
                else:
                    screen_x, screen_y = camera.world_to_screen(x, y)
                tile_index = self.TILE_INDICES.get(tile, self.TILE_INDICES[self.FLOOR])
                self._tileset.clip_draw(
                    tile_index * self.TILESET_TILE_SIZE,
                    0,
                    self.TILESET_TILE_SIZE,
                    self.TILESET_TILE_SIZE,
                    screen_x,
                    screen_y,
                    self.tile_size,
                    self.tile_size,
                )
