"""Switch-controlled routes in the maintenance wings of the six stages."""

from __future__ import annotations

from camera import Camera
from entities.door_motion import DoorMotion
from entities.player import Player
from entities.toggle_switch import ToggleSwitch
from player_vision import PlayerVision
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from switch_art import SwitchMark, draw_switch_mark
from systems.collision import AABB
from world_layer import WorldLayer


class MaintenanceSector(Stage1):
    """Match a floor switch's symbol to its shutters and route to the exit."""

    MARKS = (SwitchMark.LINKED_A, SwitchMark.LINKED_B, SwitchMark.LINKED_C,
             SwitchMark.DIAMOND, SwitchMark.RING, SwitchMark.TRIANGLE)
    SWITCHES = "123456"
    CLOSED_GATES = "abcdef"
    OPEN_GATES = "uvwxyz"
    LANTERN = "L"

    def __init__(self, tile_map: TileMap) -> None:
        self.power = 0
        self.controls = {
            tile: (1 << index, ToggleSwitch(tile_map.interaction_bounds(tile)))
            for index, marker in enumerate(self.SWITCHES)
            for tile in tile_map._find_tiles(marker)
        }
        self.gates = {
            tile: (1 << index, initially_open, DoorMotion(tile_map.bounds_for_tile(tile)))
            for markers, initially_open in ((self.CLOSED_GATES, False), (self.OPEN_GATES, True))
            for index, marker in enumerate(markers)
            for tile in tile_map._find_tiles(marker)
        }
        self.open_gates = {tile for tile, (_, initially_open, _) in self.gates.items() if initially_open}
        for tile in self.open_gates:
            self.gates[tile][2].open_fraction = 1.0
        self._gate_bounds = {tile: tile_map.bounds_for_tile(tile) for tile in self.gates}
        super().__init__(tile_map)

    def reset_vision(self) -> None:
        self.vision = PlayerVision(self.tile_map, extra_controls=(*self.controls, *self.gates))

    @property
    def closed_gate_bounds(self) -> tuple[AABB, ...]:
        return tuple(bounds for tile, bounds in self._gate_bounds.items() if tile not in self.open_gates)

    def intersects_solid(self, bounds: AABB) -> bool:
        if self.tile_map.intersects_solid(bounds):
            return True
        left, right, bottom, top = bounds
        for lo, hi, front, back in self.closed_gate_bounds:
            if left < hi and right > lo and bottom < back and top > front:
                return True
        return False

    def _vision_barriers(self) -> tuple[AABB, ...]:
        return self.closed_gate_bounds

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        for bit, switch in self.controls.values():
            previous = switch.is_on
            if switch.update((player,)) != previous:
                self.power ^= bit
        for tile, (bit, initially_open, motion) in self.gates.items():
            want_open = bool(self.power & bit) != initially_open
            if motion.update(delta_time, want_open, tile in self.open_gates, (player,)):
                self.open_gates.add(tile)
            else:
                self.open_gates.discard(tile)
        super().update(player, delta_time)

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        super().draw(camera, layer)
        for tile, (bit, _, motion) in self.gates.items():
            self.tile_map.draw_gate(tile, motion.open_fraction, camera, layer,
                                    switch_mark=self.MARKS[bit.bit_length() - 1])
        for tile, (bit, _) in self.controls.items():
            x, y = self.tile_map.position_for_tile(tile)
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
            active = bool(self.power & bit)
            self.tile_map._draw_object_tile(TileMap.SWITCH_ON if active else TileMap.SWITCH_OFF, x, y)
            size = self.tile_map.tile_size
            draw_switch_mark(x, y - size * 0.36, size / 40, self.MARKS[bit.bit_length() - 1], active)
