"""Stage 1 objective state."""

from __future__ import annotations

from camera import Camera
from clue_document import ClueDocument, draw_clue_desk
from entities.clone import Clone, CloneState
from entities.door_motion import DoorMotion
from entities.player import Player
from lab_depth import LabDepthRoom
from perspective import PerspectiveView
from player_vision import PlayerVision
from stages.journals import JOURNALS
from stages.tile_map import TileMap
from systems.collision import AABB, centered_bounds
from world_layer import WorldLayer


class Stage1:
    """Track key collection and exit completion for the first stage."""

    # The journal page on the desk next to the start (map tile ``J``).
    JOURNAL: ClueDocument | None = JOURNALS[1]

    def __init__(self, tile_map: TileMap) -> None:
        self.tile_map = tile_map
        self.open_document: ClueDocument | None = None
        journal_desks = tile_map._find_tiles(tile_map.JOURNAL_DESK)
        if len(journal_desks) > 1:
            raise ValueError("A stage holds at most one journal desk.")
        self._desks: dict[tuple[float, float], ClueDocument] = {
            tile_map.position_for_tile(tile): self.JOURNAL
            for tile in journal_desks if self.JOURNAL is not None
        }
        self.recording_start = tile_map.player_start_position()
        self.tile_map.update_exit(False)
        self.has_key = False
        self.collected_keys: set[tuple[int, int]] = set()
        self.is_complete = False
        self.door_open = False
        self._dying_echoes: list[Clone] = []
        # Presentation cues (kind, x, y) that main drains each tick; never read by logic.
        self.effect_events: list[tuple[str, float, float]] = []
        self._door_motion: DoorMotion | None = None
        self.vision_enabled = True
        self.lab_depth = LabDepthRoom(tile_map) if tile_map.zone_style is not None else None
        self.reset_vision()

    def reset_vision(self) -> None:
        self.vision = PlayerVision(self.tile_map)

    def _vision_barriers(self) -> tuple[AABB, ...] | None:
        return None

    def observe_player(self, player: Player, delta_time: float = 0.0) -> None:
        if self.lab_depth is not None:
            self.lab_depth.observe(player, delta_time)
        if self.vision_enabled:
            see_through = (
                self.door_open and self._door_motion is not None and self._door_motion.open_fraction >= 0.7
            )
            self.vision.update(player.x, player.y + player.SPRITE_FOOT_OFFSET, see_through,
                               delta_time, barriers=self._vision_barriers())

    def draw_visibility(self, camera: Camera) -> None:
        if self.vision_enabled:
            self.vision.draw(camera)
            self.vision.draw_remembered_controls(camera)

    def _draw_echo(self, echo: Player, camera: Camera | None, layer: WorldLayer | None) -> None:
        if self.vision_enabled and not self.vision.is_visible(echo.x, echo.y + echo.SPRITE_FOOT_OFFSET):
            return
        if layer is None:
            echo.draw(camera)
        else:
            layer.actor(echo, camera)

    def _start_echo_death(self, echo: Clone) -> None:
        echo.set_dead()
        self._dying_echoes.append(echo)

    def _update_echo_deaths(self, delta_time: float) -> None:
        for echo in tuple(self._dying_echoes):
            echo.update(delta_time)
            if echo.clone_state is CloneState.REMOVED:
                self._dying_echoes.remove(echo)

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        """Collect the key and complete the stage at the unlocked exit."""
        self.tile_map.update(delta_time)
        self._collect_keys(player)

        self.tile_map.update_exit(self.exit_unlocked, delta_time)
        if self.tile_map.can_exit(player.collision_bounds):
            self.is_complete = True

    def _collect_keys(self, player: Player) -> None:
        if not self.has_key:
            for tile, bounds in self.tile_map.key_locations.items():
                if tile not in self.collected_keys and player.overlaps(bounds):
                    self.collected_keys.add(tile)
            self.has_key = len(self.collected_keys) == len(self.tile_map.key_locations)

    def _reset_keys(self) -> None:
        self.collected_keys.clear()
        self.has_key = False

    @property
    def exit_unlocked(self) -> bool:
        return self.has_key

    def nearby_desk(self, player: Player) -> tuple[tuple[float, float], ClueDocument] | None:
        """Return the desk whose paper the player can read with F, if any."""
        if (self.open_document is not None or getattr(self, "failure_reason", None) is not None
                or self.is_complete):
            return None
        half = self.tile_map.tile_size * 0.8
        return next(
            ((position, document) for position, document in self._desks.items()
             if player.overlaps(centered_bounds(*position, half, half))),
            None,
        )

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        """Draw stage 1 with its current objective state."""
        self._draw_tiles(camera, layer)

    def _draw_tiles(self, camera: Camera | None, layer: WorldLayer | None, **door_and_switches) -> None:
        if self.lab_depth is not None:
            self.lab_depth.prepare(camera)
        self.tile_map.draw(
            collected_keys=frozenset(self.collected_keys),
            exit_unlocked=self.exit_unlocked,
            camera=camera,
            layer=layer,
            lab_depth=self.lab_depth,
            **door_and_switches,
        )
        self._draw_desks(camera, layer)
        for echo in self._dying_echoes:
            self._draw_echo(echo, camera, layer)

    def _draw_desks(self, camera: Camera | None, layer: WorldLayer | None) -> None:
        for x, y in self._desks:
            screen_x, screen_y = camera.world_to_screen(x, y) if camera else (x, y)
            view = camera if isinstance(camera, PerspectiveView) else None
            args = (screen_x, screen_y, self.tile_map.tile_size / 40, view)
            if layer is None:
                draw_clue_desk(*args)
            else:
                layer.add(y - self.tile_map.tile_size / 2, draw_clue_desk, *args)
