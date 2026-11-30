"""A stage built around transferable device motion."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from math import ceil, floor, hypot
from pathlib import Path

from camera import Camera
from entities.clone import CloneState
from entities.player import Player
from echo_art import draw_echo_plate
from interaction_prompt import draw_f_keycap
from lab_depth import LabDepthRoom, LabModel
from lift_art import draw_lift_background, draw_lift_platform
from motion_art import (
    DEVICE_TILE_SIZE, draw_fire_shutter, draw_motion_device, draw_shutter_threshold,
    draw_transfer_deck, motion_device_bounds, motion_device_prompt_point,
)
from perspective import PerspectiveView
from player_vision import PlayerVision
from point_light import Occluder
from stair_art import STAIR_RISE, draw_stairs, stair_opening_bounds
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.device_tasks import DeviceTask, TaskInput
from systems.echo_session import EchoSession
from systems.input_recorder import RecordedPose
from systems.motion import LOGIC_FPS, MotionDevice, MotionNetwork, MotionPattern, MotionStep
from water_art import draw_flood_deck, draw_flood_water
from world_layer import WorldLayer


def overlaps(a: AABB, b: AABB) -> bool:
    return a[0] < b[1] and a[1] > b[0] and a[2] < b[3] and a[3] > b[2]


def area(tile_map: TileMap, tiles: list[int]) -> AABB:
    x, row, width, height = tiles
    left, _, _, top = tile_map.bounds_for_tile((x, row))
    return left, left + width * tile_map.tile_size, top - height * tile_map.tile_size, top


def covered_tiles(bounds: AABB, size: int) -> Iterator[tuple[int, int]]:
    left, right, bottom, top = bounds
    return ((x, y) for x in range(floor(left / size), ceil(right / size))
            for y in range(floor(bottom / size), ceil(top / size)))


@dataclass(frozen=True)
class Control:
    name: str
    tile: tuple[int, int]
    device_id: str
    bounds: AABB
    task_id: str


@dataclass(frozen=True)
class DeviceWork:
    control: Control
    job: DeviceTask
    pattern: MotionPattern
    connecting: bool
    outcome: str
    warning: bool = False


@dataclass(frozen=True)
class Passage:
    kind: str
    bounds: AABB
    device_id: str | None
    lower: float
    upper: float
    floor: int
    echo_plate: AABB | None = None

    def is_open(self, pose: float) -> bool:
        return self.lower <= pose <= self.upper


@dataclass(frozen=True)
class FloodedFloor:
    floor: int
    device_id: str
    dry_pose: float
    tile_size: int
    decks: tuple[AABB, ...]
    safe_tiles: frozenset[tuple[int, int]]
    floats: tuple[tuple[Passage, frozenset[tuple[int, int]]], ...]

    @property
    def deck_height(self) -> float:
        return self.tile_size * 0.65

    def water_height(self, pose: float) -> float:
        return self.tile_size * 0.5 * (1 - pose)

    def float_height(self, pose: float) -> float:
        return self.water_height(pose) + self.tile_size * 0.15

    def is_submerged(self, bounds: AABB, pose: float, open_floats: tuple[Passage, ...]) -> bool:
        if pose >= self.dry_pose:
            return False
        flotation = tuple(tiles for passage, tiles in self.floats if passage in open_floats)
        return any(tile not in self.safe_tiles and not any(tile in tiles for tiles in flotation)
                   for tile in covered_tiles(bounds, self.tile_size))

    def surface_height(self, bounds: AABB, pose: float, open_floats: tuple[Passage, ...]) -> float:
        """Blend the draw height as the player's footprint crosses a platform edge."""
        left, right, bottom, top = bounds
        footprint = (right - left) * (top - bottom)
        support = 0.0
        surfaces = [(deck, self.deck_height) for deck in self.decks]
        surfaces.extend((passage.bounds, self.float_height(pose)) for passage in open_floats)
        for (x1, x2, y1, y2), elevation in surfaces:
            width = max(0.0, min(right, x2) - max(left, x1))
            depth = max(0.0, min(top, y2) - max(bottom, y1))
            support += width * depth * elevation
        return support / footprint


@dataclass(frozen=True)
class Portal:
    floor: int
    tile: tuple[int, int]
    destination: int
    arrival: tuple[int, int]
    lift: str | None = None
    stair_exit: tuple[int, int] | None = None

    @property
    def stair_outside(self) -> tuple[int, int]:
        assert self.stair_exit is not None
        x, row = self.stair_exit
        return x - self.tile[0], self.tile[1] - row


@dataclass
class StairTravel:
    entrance: Portal
    origin: tuple[float, float]
    target: tuple[float, float]
    elapsed: float = 0.0
    emerging: bool = False


@dataclass(frozen=True)
class LiftShaft:
    device_id: str
    docks: tuple[Portal, Portal]
    origins: tuple[tuple[float, float], tuple[float, float]]
    bottom: tuple[float, float]
    top: tuple[float, float]

    def position(self, pose: float) -> tuple[float, float]:
        travel = pose * pose * (3 - 2 * pose)
        return self.bottom[0], self.bottom[1] + (self.top[1] - self.bottom[1]) * travel


class MotionStage(Stage1):
    """Use the same timing pattern to drive different kinds of traversal."""

    STAIR_TRAVEL_SECONDS = 0.48

    @classmethod
    def from_file(cls, path: Path, size: int, style: int, tint: tuple[int, int, int]) -> MotionStage:
        return cls(json.loads(path.read_text(encoding="utf-8")), size, style, tint)

    def __init__(self, spec: dict, size: int, style: int, tint: tuple[int, int, int]) -> None:
        self._layout = spec, size, style, tint
        rows = spec["floors"] if "floors" in spec else (spec["rows"],)
        self.floors = tuple(TileMap(layout, size, TileMap.LAB_TILESET_PATH, require_goal=False)
                            for layout in rows)
        for index, tile_map in enumerate(self.floors):
            tile_map.zone_style = spec.get("floor_styles", (style,) * len(self.floors))[index]
            tile_map.environment_tint = tint
        self.start_floor = spec.get("start_floor", 0)
        self.floor = self.start_floor
        super().__init__(self.floors[self.floor])
        self._views = {self.floor: (self.vision, self.lab_depth)}
        self._floor_keys = {index: set() for index in range(len(self.floors))}
        self.collected_keys = self._floor_keys[self.floor]
        self._key_count = sum(len(floor.key_locations) for floor in self.floors)
        self.failure_reason: str | None = None
        self.device_work: DeviceWork | None = None
        self.echo = EchoSession()
        self._echo_open: set[Passage] = set()
        self._failure_ticks = 0
        self._ride: Portal | None = None
        self._stairs: StairTravel | None = None
        self._ride_offset = (0.0, 0.0)
        self.name = spec["name"]
        self.hint = spec["hint"]
        self.floor_hints = spec.get("floor_hints", [self.hint] * len(self.floors))
        patterns = {
            key: MotionPattern(value["name"], tuple(MotionStep(*step) for step in value["steps"]))
            for key, value in spec["patterns"].items()
        }
        owned = [value["pattern"] for value in spec["devices"].values() if "pattern" in value]
        if len(owned) != len(set(owned)) or set(owned) != set(patterns):
            raise ValueError("Each motion pattern needs one initial device.")
        self.motion = MotionNetwork({
            key: MotionDevice(value["pose"], patterns[value["pattern"]] if "pattern" in value else None)
            for key, value in spec["devices"].items()
        })
        self._device_art = {key: value.get("art", "spare_socket") for key, value in spec["devices"].items()}
        controls_by_floor = [[] for _ in self.floors]
        for item in spec["controls"]:
            floor = item.get("floor", 0)
            tile_map = self.floors[floor]
            tile = tuple(item["tile"])
            device_id = item["device"]
            bounds = motion_device_bounds(self._device_art[device_id], tile_map.position_for_tile(tile),
                                          tile_map.tile_size)
            controls_by_floor[floor].append(Control(item["name"], tile, device_id, bounds,
                                                     item.get("task", "socket")))
        self._controls_by_floor = tuple(map(tuple, controls_by_floor))
        passages = []
        for item in spec["passages"]:
            floor_index = item.get("floor", 0)
            tile_map = self.floors[floor_index]
            plate = tile_map.interaction_bounds(tuple(item["echo_plate"])) if "echo_plate" in item else None
            passages.append(Passage(item["kind"], area(tile_map, item["area"]), item.get("device"),
                                    *item.get("open", (0, 1)), floor_index, plate))
        self._passages = tuple(passages)
        self.flood = self._build_flood(spec.get("flood"))
        self.portals = tuple(
            Portal(item["floor"], tuple(item["tile"]), item["destination"], tuple(item["arrival"]),
                   item.get("lift"), tuple(item["stair_exit"]) if "stair_exit" in item else None)
            for item in spec.get("portals", ())
        )
        self._stair_connections = self._build_stairs()
        self.shaft = self._build_shaft()
        if self.shaft is not None:
            self._floor_view(1 - self.floor)

    def _build_flood(self, spec: dict | None) -> FloodedFloor | None:
        if spec is None:
            return None
        floor_index = spec["floor"]
        tile_map = self.floors[floor_index]
        size = tile_map.tile_size
        decks = tuple(area(tile_map, tiles) for tiles in spec["decks"])
        safe_tiles = frozenset(tile for deck in decks for tile in covered_tiles(deck, size))
        floats = tuple((passage, frozenset(covered_tiles(passage.bounds, size))) for passage in self._passages
                       if passage.kind == "float" and passage.floor == floor_index)
        return FloodedFloor(floor_index, spec["device"], spec["dry_pose"], size, decks, safe_tiles, floats)

    def _build_stairs(self) -> dict[Portal, Portal]:
        stairs = {(portal.floor, portal.tile): portal for portal in self.portals if portal.lift is None}
        connected = {}
        for portal in stairs.values():
            if portal.stair_exit is None or sum(map(abs, portal.stair_outside)) != 1:
                raise ValueError("A staircase needs an adjacent exit tile.")
            tile_map = self.floors[portal.floor]
            x, row = portal.stair_exit
            if tile_map.is_wall_at(x, tile_map.height - row - 1):
                raise ValueError("A staircase exit must lead to a walkable tile.")
            destination = stairs.get((portal.destination, portal.arrival))
            if destination is None or (destination.destination, destination.arrival) != (portal.floor, portal.tile):
                raise ValueError("A staircase needs a matching landing.")
            connected[portal] = destination
        return connected

    def _build_shaft(self) -> LiftShaft | None:
        docks = sorted((portal for portal in self.portals if portal.lift is not None),
                       key=lambda portal: portal.floor)
        if not docks:
            return None
        if (len(self.floors) != 2 or len(docks) != 2 or docks[0].lift != docks[1].lift
                or tuple(dock.floor for dock in docks) != (0, 1)
                or any(dock.destination != other.floor or dock.arrival != other.tile
                       for dock, other in (docks, docks[::-1]))):
            raise ValueError("A freight lift needs matching lower and upper docks.")
        lower, upper = self.floors
        bottom_x, bottom_y = lower.position_for_tile(docks[0].tile)
        top_x, top_y = upper.position_for_tile(docks[1].tile)
        horizontal_offset = bottom_x - top_x
        lower_origin = max(0.0, -horizontal_offset), 0.0
        upper_origin = max(0.0, horizontal_offset), (lower.height + 2.5) * lower.tile_size
        shaft_x = lower_origin[0] + bottom_x
        return LiftShaft(docks[0].lift, (docks[0], docks[1]), (lower_origin, upper_origin),
                         (shaft_x, bottom_y), (shaft_x, top_y + upper_origin[1]))

    def floor_origin(self, floor: int) -> tuple[float, float]:
        return self.shaft.origins[floor] if self.shaft is not None else (0.0, 0.0)

    @property
    def scene_size(self) -> tuple[float, float]:
        if self.shaft is None:
            return self.tile_map.width * self.tile_map.tile_size, self.tile_map.height * self.tile_map.tile_size
        return (
            max(x + floor.width * floor.tile_size for floor, (x, _) in zip(self.floors, self.shaft.origins)),
            max(y + floor.height * floor.tile_size for floor, (_, y) in zip(self.floors, self.shaft.origins)),
        )

    def scene_player_position(self, player: Player) -> tuple[float, float]:
        if self._ride is not None:
            x, y = self.shaft.position(self.motion.devices[self.shaft.device_id].pose)
            dx, dy = self._ride_offset
            return x + dx, y + dy - player.SPRITE_FOOT_OFFSET
        x, y = self.floor_origin(self.floor)
        return player.x + x, player.y + y

    def scene_camera_position(self, player: Player) -> tuple[float, float]:
        x, y = self.scene_player_position(player)
        if self.shaft is None:
            return x, y
        lower, upper = self.shaft.bottom[1], self.shaft.top[1]
        if self.in_transit:
            weight = 1.0
        else:
            dock_y = (lower, upper)[self.floor]
            distance = hypot(x - self.shaft.bottom[0], y + player.SPRITE_FOOT_OFFSET - dock_y)
            weight = max(0.0, 1.0 - distance / (3 * self.tile_map.tile_size))
        return x, y + ((lower + upper) / 2 - y) * (0.43 * weight)

    def visible_lift_room(self) -> tuple[int, float] | None:
        """Rooms are visible through their own landing, with solid shaft between them."""
        if self.shaft is None or not self.in_transit:
            return self.floor, 1.0
        pose = self.motion.devices[self.shaft.device_id].pose
        floor = int(pose > 0.5)
        proximity = 1.0 - abs(pose - floor) / 0.28
        if proximity <= 0:
            return None
        return floor, proximity * proximity * (3 - 2 * proximity)

    def fresh(self) -> MotionStage:
        stage = type(self)(*self._layout)
        stage.vision_enabled = self.vision_enabled
        return stage

    @property
    def carried_name(self) -> str:
        return self.motion.carried.name if self.motion.carried is not None else "빈 슬롯"

    @property
    def controls(self) -> tuple[Control, ...]:
        return self._controls_by_floor[self.floor]

    @property
    def passages(self) -> tuple[Passage, ...]:
        return tuple(passage for passage in self._passages if passage.floor == self.floor)

    @property
    def restart_ready(self) -> bool:
        return self.failure_reason is not None and self._failure_ticks == 0

    @property
    def in_transit(self) -> bool:
        return self._ride is not None

    @property
    def on_stairs(self) -> bool:
        return self._stairs is not None

    @property
    def stairs_fade(self) -> float:
        if self._stairs is None:
            return 0.0
        progress = self._stairs.elapsed / self.STAIR_TRAVEL_SECONDS
        edge = 1 - progress if self._stairs.emerging else progress
        fade = max(0.0, min(1.0, (edge - 0.42) / 0.58))
        return fade * fade * (3 - 2 * fade)

    def stair_player_height(self, player: Player) -> float:
        if self._stairs is None:
            return 0.0
        entrance = self._stairs.entrance
        x, y = self.tile_map.position_for_tile(entrance.tile)
        dx, dy = entrance.stair_outside
        outside_distance = (player.x - x) * dx + (player.y + player.SPRITE_FOOT_OFFSET - y) * dy
        progress = max(0.0, min(1.0, 0.5 - outside_distance / self.tile_map.tile_size))
        direction = 1 if entrance.destination > entrance.floor else -1
        return progress * STAIR_RISE * direction

    def player_draw_height(self, player: Player) -> float:
        return self.stair_player_height(player) + self._deck_height(player, self.floor)

    def _deck_height(self, actor: Player, floor_index: int) -> float:
        flood = self.flood
        if flood is None or flood.floor != floor_index:
            return 0.0
        pose = self.motion.devices[flood.device_id].pose
        return flood.surface_height(actor.collision_bounds, pose, self._open_floats())

    @property
    def exit_unlocked(self) -> bool:
        return self.tile_map.exit_position is not None and self.has_key

    def nearby_portal(self, player: Player) -> Portal | None:
        for portal in self.portals:
            if portal.floor != self.floor:
                continue
            if portal.lift is None:
                if player.overlaps(self.tile_map.interaction_bounds(portal.tile)):
                    return portal
            else:
                x, y = self.tile_map.position_for_tile(portal.tile)
                if hypot(player.x - x, player.y + player.SPRITE_FOOT_OFFSET - y) <= self.tile_map.tile_size * 1.2:
                    return portal
        return None

    def _interaction_blocked(self) -> bool:
        return (self.failure_reason is not None or self.is_complete or self.in_transit
                or self.on_stairs or self.device_work is not None)

    def finish_echo_round(self, player: Player) -> bool:
        if self.failure_reason is not None or self.is_complete or self.device_work is not None:
            return False
        if not any(p.echo_plate is not None for p in self._passages):
            return False
        tile_map = self.floors[self.start_floor]
        x, y = tile_map.player_start_position()
        size = tile_map.width * tile_map.tile_size, tile_map.height * tile_map.tile_size
        if not self.echo.replay_round(player, RecordedPose(self.start_floor, x, y), size, self.intersects_solid):
            return False
        self._echo_open.clear()
        self._ride = self._stairs = None
        self._ride_offset = (0.0, 0.0)
        self.floor = self.start_floor
        self.tile_map = tile_map
        self.collected_keys = self._floor_keys[self.floor]
        self.vision, self.lab_depth = self._floor_view(self.floor)
        return True

    def record_echo_frame(self, player: Player, *, moved: bool) -> None:
        x, y = self.scene_player_position(player)
        ox, oy = self.floor_origin(self.floor)
        self.echo.record(player, RecordedPose(self.floor, x - ox, y - oy, self.player_draw_height(player)),
                         moved=moved)

    def dismiss_echo(self) -> None:
        self.echo.dismiss()
        self._echo_open.intersection_update(self.passages)

    def _boardable_lift(self, player: Player) -> Portal | None:
        if self._interaction_blocked():
            return None
        portal = self.nearby_portal(player)
        if portal is None or portal.lift is None:
            return None
        lift = self.motion.devices[portal.lift]
        return portal if lift.pattern is not None and self._lift_at_floor(lift.pose, portal.floor) else None

    def use_portal(self, player: Player) -> bool:
        portal = self._boardable_lift(player)
        if portal is None:
            return False
        self._board(player, portal, center=True)
        return True

    def _stair_threshold(self, portal: Portal, player: Player) -> tuple[float, float]:
        tile_map = self.floors[portal.floor]
        x, y = tile_map.position_for_tile(portal.tile)
        dx, dy = portal.stair_outside
        depth = tile_map.tile_size * 0.42
        return x - dx * depth, y - dy * depth - player.SPRITE_FOOT_OFFSET

    def _start_stairs(self, player: Player, portal: Portal) -> None:
        self._stairs = StairTravel(portal, (player.x, player.y), self._stair_threshold(portal, player))

    def _tick_stairs(self, player: Player, delta_time: float) -> None:
        if self._stairs is None:
            left, right, bottom, top = player.collision_bounds
            half_area = (right - left) * (top - bottom) / 2
            for portal in self._stair_connections:
                if portal.floor != self.floor:
                    continue
                center = self.tile_map.position_for_tile(portal.tile)
                stair_left, stair_right, stair_bottom, stair_top = stair_opening_bounds(
                    center, portal.stair_outside, self.tile_map.tile_size,
                )
                width = max(0.0, min(right, stair_right) - max(left, stair_left))
                height = max(0.0, min(top, stair_top) - max(bottom, stair_bottom))
                if width * height >= half_area:
                    self._start_stairs(player, portal)
                    break
            return

        travel = self._stairs
        travel.elapsed = min(self.STAIR_TRAVEL_SECONDS, travel.elapsed + delta_time)
        progress = travel.elapsed / self.STAIR_TRAVEL_SECONDS
        x = travel.origin[0] + (travel.target[0] - travel.origin[0]) * progress
        y = travel.origin[1] + (travel.target[1] - travel.origin[1]) * progress
        player.walk_scripted_to(x, y, delta_time)
        if progress < 1.0:
            return
        if travel.emerging:
            self._stairs = None
            return
        destination = self._stair_connections[travel.entrance]
        self._enter_floor(player, travel.entrance)
        origin = self._stair_threshold(destination, player)
        x, y = self.tile_map.position_for_tile(destination.stair_exit)
        player.move_to(*origin)
        self._stairs = StairTravel(destination, origin, (x, y - player.SPRITE_FOOT_OFFSET), emerging=True)

    @staticmethod
    def _lift_at_floor(pose: float, floor: int) -> bool:
        return pose == floor

    def _dock_bounds(self) -> AABB:
        assert self.shaft is not None
        return self.tile_map.bounds_for_tile(self.shaft.docks[self.floor].tile)

    def _foot_over_dock(self, player: Player) -> bool:
        bounds = self._dock_bounds()
        left, right, bottom, top = player.collision_bounds
        return bounds[0] <= left and right <= bounds[1] and bounds[2] <= bottom and top <= bounds[3]

    def near_lift_shaft(self, player: Player) -> bool:
        if self.shaft is None:
            return False
        if self.in_transit:
            return True
        x, y = self.tile_map.position_for_tile(self.shaft.docks[self.floor].tile)
        size = self.tile_map.tile_size
        foot_y = player.y + player.SPRITE_FOOT_OFFSET
        return abs(player.x - x) < size and abs(foot_y - y) < size * 1.5

    def on_lift(self, player: Player) -> bool:
        return self._ride is not None or (
            self.shaft is not None
            and self._lift_at_floor(self.motion.devices[self.shaft.device_id].pose, self.floor)
            and self._foot_over_dock(player)
        )

    def _board(self, player: Player, portal: Portal, *, center: bool = False) -> None:
        x, y = self.tile_map.position_for_tile(portal.tile)
        if center and not self._foot_over_dock(player):
            player.move_to(x, y - player.SPRITE_FOOT_OFFSET)
        self._ride = portal
        self._ride_offset = player.x - x, player.y + player.SPRITE_FOOT_OFFSET - y

    def _enter_floor(self, player: Player, portal: Portal, *, riding: bool = False) -> None:
        self.floor = portal.destination
        self.tile_map = self.floors[self.floor]
        self.collected_keys = self._floor_keys[self.floor]
        self.vision, self.lab_depth = self._floor_view(self.floor)
        x, y = self.tile_map.position_for_tile(portal.arrival)
        if riding:
            dx, dy = self._ride_offset
            x, y = x + dx, y + dy
        size = self.tile_map.tile_size
        player.enter_map(x, y - player.SPRITE_FOOT_OFFSET, self.tile_map.width * size,
                         self.tile_map.height * size, keep_input=riding)

    def _floor_view(self, floor: int) -> tuple[PlayerVision, LabDepthRoom]:
        if floor not in self._views:
            tile_map = self.floors[floor]
            self._views[floor] = PlayerVision(tile_map), LabDepthRoom(tile_map)
        return self._views[floor]

    def observe_player(self, player: Player, delta_time: float = 0.0) -> None:
        super().observe_player(player, delta_time)
        if self.shaft is None or not self.vision_enabled:
            return
        floor = 1 - self.floor
        vision, _ = self._floor_view(floor)
        room = self.visible_lift_room()
        if room is not None and room[0] == floor:
            x, y = self.floors[floor].position_for_tile(self.shaft.docks[floor].tile)
            vision.update(x, y, False, delta_time)
        else:
            vision.leave_view(delta_time)

    def draw_floor_visibility(self, floor: int, camera: Camera) -> None:
        if self.vision_enabled:
            vision, _ = self._floor_view(floor)
            vision.draw(camera)
            vision.draw_remembered_controls(camera)

    def nearby_control(self, player: Player) -> Control | None:
        foot_y = player.y + player.SPRITE_FOOT_OFFSET
        nearest = None
        distance = (self.tile_map.tile_size * 1.45) ** 2
        for control in self.controls:
            x, y = self.tile_map.position_for_tile(control.tile)
            squared = (player.x - x) ** 2 + (foot_y - y) ** 2
            if squared < distance:
                nearest, distance = control, squared
        return nearest

    def control_prompt(self, player: Player) -> tuple[Control, bool] | None:
        if self._interaction_blocked():
            return None
        control = self.nearby_control(player)
        if control is None or self._boardable_lift(player) is not None:
            return None
        device = self.motion.devices[control.device_id]
        ready = (device.pattern is None) != (self.motion.carried is None)
        if ready:
            ready = not any(passage.device_id == control.device_id and passage.kind != "shutter"
                            and player.overlaps(passage.bounds) for passage in self.passages)
        return control, ready

    def control_hint(self, player: Player) -> str:
        if self.failure_reason is not None:
            return self.failure_reason
        if self._stairs is not None:
            travel = self._stairs
            target = travel.entrance.floor if travel.emerging else travel.entrance.destination
            return f"계단 · {target + 1}층 {'도착' if travel.emerging else '이동 중'}"
        if self._ride is not None:
            ride = self._ride
            pose = self.motion.devices[ride.lift].pose
            if self._lift_at_floor(pose, ride.floor):
                return "화물 리프트 · 정차 중, 출발을 기다리세요"
            direction = "상승" if ride.destination > ride.floor else "하강"
            return f"화물 리프트 · {ride.destination + 1}층으로 {direction} 중"
        portal = self.nearby_portal(player)
        if portal is not None:
            if portal.lift is not None:
                lift = self.motion.devices[portal.lift]
                if lift.pattern is None:
                    return "화물 리프트 · 패턴을 연결하세요"
                if not self._lift_at_floor(lift.pose, portal.floor):
                    return "화물 리프트가 이 층에 도착할 때까지 기다리세요"
                if self._foot_over_dock(player):
                    return "화물 리프트 · 정차 중, 방향키로 내리거나 출발을 기다리세요"
                return f"화물 리프트 · 발판에 올라가거나 F로 탑승 · {portal.destination + 1}층"
            return f"계단 · 입구로 걸어 들어가면 {portal.destination + 1}층으로 이동"
        control = self.nearby_control(player)
        if control is None:
            flood = self.flood
            if flood is not None and flood.floor == self.floor:
                pose = self.motion.devices[flood.device_id].pose
                if self.exit_unlocked:
                    return "물이 차기 전에 높은 발판으로 돌아가 출구로 이동하세요"
                if pose >= flood.dry_pose:
                    return "배수 완료 · 바닥을 건너 높은 발판으로 이동하세요"
                if self._open_floats():
                    return "1층 침수 · 높은 발판과 물에 뜬 발판을 이용하세요"
                return "1층 침수 · 높은 발판에서 배수를 기다리세요"
            return self.floor_hints[self.floor] if not self.exit_unlocked else "열린 출구를 통과하세요"
        device = self.motion.devices[control.device_id]
        carried = self.motion.carried
        if device.pattern is None:
            if carried is None:
                return f"{control.name} · 연결부 비어 있음"
            target = carried.steps[0].target
            lift_control = self.shaft is not None and control.device_id == self.shaft.device_id
            if lift_control:
                target = next((step.target for step in carried.steps if step.target != device.pose), target)
            opening, closing = ("상승", "하강") if lift_control else ("열림 방향", "닫힘 방향")
            direction = opening if target > device.pose else closing if target < device.pose else "현재 위치"
            holds = " / ".join(f"{step.hold_ticks / LOGIC_FPS:.2g}초" for step in carried.steps)
            return f"F 연결 작업 · {control.name} · 첫 동작 {direction} · 정지 {holds}"
        if carried is not None:
            return f"{control.name} · 휴대 중인 패턴을 빈 장치에 연결하세요"
        return f"F 추출 작업 · {control.name} · {device.pattern.name}"

    def _work_outcome(self, control: Control, connecting: bool, pose: float) -> tuple[str, bool]:
        passages = tuple(passage for passage in self._passages if passage.device_id == control.device_id)
        bridge = next((passage for passage in passages if passage.kind == "bridge"), None)
        if not connecting:
            if bridge is not None and not bridge.is_open(pose):
                return "지금 꺼내면 길이 막힌 채 멈춰요. Esc로 닫고 발판이 맞닿을 때 다시 여세요.", True
            if bridge is not None:
                return "완료하면 발판이 통로에 맞닿은 채 멈추고, 움직임을 들고 갈 수 있어요.", False
            return "완료하면 장치가 이 위치에서 멈추고, 움직임을 들고 갈 수 있어요.", False
        if self.shaft is not None and control.device_id == self.shaft.device_id:
            return "완료하면 화물 리프트가 움직여 2층에 올라갈 수 있어요.", False
        if self.flood is not None and control.device_id == self.flood.device_id:
            return "완료하면 1층의 물이 주기적으로 빠져 바닥을 건널 수 있어요.", False
        if any(passage.kind == "shutter" for passage in passages):
            return "완료하면 셔터가 작동해요. 분신이 압력판을 누르는 동안 통과하세요.", False
        if bridge is not None:
            return "완료하면 멈춰 있던 발판이 다시 움직여요.", False
        return "완료하면 움직임이 장치에 들어가요. 나중에 다시 꺼낼 수 있어요.", False

    def interact(self, player: Player) -> bool:
        prompt = self.control_prompt(player)
        if prompt is None or not prompt[1]:
            return False
        control, _ = prompt
        device = self.motion.devices[control.device_id]
        pattern = device.pattern or self.motion.carried
        assert pattern is not None
        connecting = device.pattern is None
        outcome, warning = self._work_outcome(control, connecting, device.pose)
        self.device_work = DeviceWork(control, DeviceTask(control.task_id), pattern,
                                      connecting, outcome, warning)
        return True

    def do_device_task(self, action: TaskInput) -> None:
        work = self.device_work
        if work is None:
            return
        work.job.press(action)
        if work.job.complete:
            device_id = work.control.device_id
            self.motion.transfer(device_id, depart=self.shaft is not None and device_id == self.shaft.device_id)
            self.device_work = None

    def blocked_passages(self) -> tuple[Passage, ...]:
        return tuple(passage for passage in self.passages if not self.passage_open(passage))

    def echo_latch_open(self, passage: Passage) -> bool:
        return passage.echo_plate is None or passage in self._echo_open

    def _passage_pose(self, passage: Passage) -> float:
        return self.motion.devices[passage.device_id].pose if passage.device_id is not None else 1.0

    def passage_open(self, passage: Passage) -> bool:
        return passage.is_open(self._passage_pose(passage)) and self.echo_latch_open(passage)

    def _open_floats(self) -> tuple[Passage, ...]:
        assert self.flood is not None
        return tuple(passage for passage, _ in self.flood.floats if self.passage_open(passage))

    def _water_blocks(self, bounds: AABB) -> bool:
        flood = self.flood
        return (flood is not None and flood.floor == self.floor
                and flood.is_submerged(bounds, self.motion.devices[flood.device_id].pose, self._open_floats()))

    def intersects_solid(self, bounds: AABB) -> bool:
        if self.shaft is not None:
            pose = self.motion.devices[self.shaft.device_id].pose
            if not self._lift_at_floor(pose, self.floor) and overlaps(bounds, self._dock_bounds()):
                return True
        return (
            self.tile_map.intersects_solid(bounds)
            or any(overlaps(bounds, control.bounds) for control in self.controls)
            or any(overlaps(bounds, passage.bounds) for passage in self.blocked_passages())
            or self._water_blocks(bounds)
        )

    def _vision_barriers(self) -> tuple[AABB, ...]:
        return tuple(passage.bounds for passage in self.blocked_passages()
                     if passage.kind in ("shutter", "echo_gate"))

    def echo_on_plate(self, passage: Passage) -> bool:
        clone = self.echo.clone
        if clone is None or self.echo.floor != passage.floor or passage.echo_plate is None:
            return False
        if clone.clone_state not in (CloneState.REPLAY, CloneState.WARNING):
            return False
        left, right, bottom, top = passage.echo_plate
        y = clone.y + clone.SPRITE_FOOT_OFFSET
        return left <= clone.x <= right and bottom <= y <= top

    def _tick_echo(self, player: Player, delta_time: float) -> None:
        clone = self.echo.clone
        if clone is not None:
            prior_floor = self.echo.floor
            clone.update(delta_time, player if prior_floor == self.floor else None)
            if self.echo.floor != prior_floor:
                tile_map = self.floors[self.echo.floor]
                clone.enter_map(clone.x, clone.y, tile_map.width * tile_map.tile_size,
                                tile_map.height * tile_map.tile_size)
            if (clone.clone_state is CloneState.CHASE and self.echo.floor == self.floor
                    and not (self.in_transit or self.on_stairs)
                    and clone.overlaps(player.collision_bounds)):
                self._fail(player, "각성한 분신에게 잡혔어요 · Backspace로 분신을 지울 수 있어요")
                return
        for passage in self._passages:
            if passage.echo_plate is None:
                continue
            if self.echo_on_plate(passage):
                self._echo_open.add(passage)
            elif passage.kind == "float" or passage.floor != self.floor or not player.overlaps(passage.bounds):
                self._echo_open.discard(passage)

    def _fail(self, player: Player, reason: str) -> None:
        self.failure_reason = reason
        self._failure_ticks = 44
        player.set_dead()

    def update(self, player: Player, delta_time: float = 1 / LOGIC_FPS) -> None:
        if self.failure_reason is not None:
            self._failure_ticks = max(0, self._failure_ticks - 1)
            return
        self._tick_echo(player, delta_time)
        if self.failure_reason is not None:
            return
        floats = tuple(passage for passage in self.passages if passage.kind == "float")
        for device_id, device in self.motion.devices.items():
            affected = tuple(passage for passage in self.passages
                             if passage.device_id == device_id and passage.kind != "float"
                             and player.overlaps(passage.bounds))
            if self.shaft is not None and device_id == self.shaft.device_id:
                self._tick_lift(player, device)
            else:
                device.tick(lambda pose: any(not passage.is_open(pose) for passage in affected))
        if self._ride is not None:
            ride = self._ride
            if self._lift_at_floor(self.motion.devices[ride.lift].pose, ride.destination):
                self._ride = None
                self._enter_floor(player, ride, riding=True)
        if self._water_blocks(player.collision_bounds) or any(
            not self.passage_open(passage)
            and player.overlaps(passage.bounds) for passage in floats
        ):
            self._fail(player, "발판이 내려갔거나 물이 차올랐어요 · 높은 발판에서 기다리세요")
            return
        if not self.in_transit:
            self._tick_stairs(player, delta_time)
        for floor in self.floors:
            if floor is not self.tile_map:
                floor.update(delta_time)
        self.tile_map.update(delta_time)
        if not self.has_key:
            for tile, bounds in self.tile_map.key_locations.items():
                if tile not in self.collected_keys and player.overlaps(bounds):
                    self.collected_keys.add(tile)
            self.has_key = sum(map(len, self._floor_keys.values())) == self._key_count
        self.tile_map.update_exit(self.exit_unlocked, delta_time)
        self.is_complete = self.tile_map.can_exit(player.collision_bounds)

    def _tick_lift(self, player: Player, device: MotionDevice) -> None:
        docked = self._lift_at_floor(device.pose, self.floor)
        at_edge = (docked and self._ride is None and player.overlaps(self._dock_bounds())
                   and not self._foot_over_dock(player))
        device.tick(lambda pose: at_edge and not self._lift_at_floor(pose, self.floor))
        if docked and not self._lift_at_floor(device.pose, self.floor) and self._ride is None:
            if self._foot_over_dock(player):
                self._board(player, self.shaft.docks[self.floor])

    def keys_on_floor(self, floor: int) -> set[tuple[int, int]]:
        return self._floor_keys[floor]

    def draw_control_prompt(self, player: Player, camera: Camera) -> None:
        prompt = self.control_prompt(player)
        if prompt is None:
            return
        control, ready = prompt
        camera = camera.local_view(*self.floor_origin(self.floor))
        x, y = camera.world_to_screen(*self.tile_map.position_for_tile(control.tile))
        view = camera if isinstance(camera, PerspectiveView) else None
        model = LabModel(x, y, self.tile_map.tile_size / DEVICE_TILE_SIZE, view)
        x, y = motion_device_prompt_point(model, self._device_art[control.device_id])
        draw_f_keycap(x, y + 13, ready=ready)

    def draw_floor(self, floor: int, camera: Camera, layer: WorldLayer) -> None:
        tile_map = self.floors[floor]
        view = camera if isinstance(camera, PerspectiveView) else None
        # The active floor keeps the player-relative wall fade and its own fog.
        if floor == self.floor:
            super().draw(camera, layer)
        else:
            _, depth = self._floor_view(floor)
            tile_map.draw(collected_keys=self.keys_on_floor(floor), camera=camera, layer=layer,
                          lab_depth=depth)
        flood = self.flood
        base_height = 0.0
        if flood is not None and flood.floor == floor:
            pose = self.motion.devices[flood.device_id].pose
            size = tile_map.tile_size
            waterline = flood.water_height(pose)
            inside = (size, (tile_map.width - 1) * size, size, (tile_map.height - 1) * size)
            draw_flood_water(camera, inside, waterline, 1 - pose, tile_map.environment_elapsed)
            base_height = flood.deck_height
            for deck in flood.decks:
                draw_flood_deck(camera, deck, base_height, waterline)
            for passage in self._open_floats():
                draw_flood_deck(camera, passage.bounds, flood.float_height(pose), waterline, floating=True)
        for passage in self._passages:
            if passage.floor != floor:
                continue
            if passage.echo_plate is not None:
                draw_echo_plate(camera, passage.echo_plate, base_height, self.echo_on_plate(passage))
            if passage.kind != "float":
                self._draw_passage(passage, self._passage_pose(passage), camera, layer,
                                   self._device_art.get(passage.device_id, ""), self.echo_latch_open(passage))
        clone = self.echo.clone
        if clone is not None and self.echo.floor == floor:
            x, y = camera.world_to_screen(clone.x, clone.y + clone.SPRITE_FOOT_OFFSET)
            pose = clone.replay_pose
            height = (pose.height if pose is not None and clone.clone_state is not CloneState.CHASE
                      else self._deck_height(clone, floor))
            px, py = camera.raised_point(x, y, height)
            layer.actor(clone, camera.local_view(px - x, py - y))
        for portal in self.portals:
            if portal.floor == floor and portal.lift is None:
                center = tile_map.position_for_tile(portal.tile)
                draw_stairs(camera, center, portal.stair_outside, tile_map.tile_size,
                            portal.destination > portal.floor, base_height)
        for control in self._controls_by_floor[floor]:
            device = self.motion.devices[control.device_id]
            x, y = tile_map.position_for_tile(control.tile)
            sx, sy = camera.world_to_screen(x, y)
            model = LabModel(sx, sy, tile_map.tile_size / DEVICE_TILE_SIZE, view)
            layer.add(y, draw_motion_device, model, self._device_art[control.device_id],
                      device.pose, device.pattern is not None)

    def draw_lift_background(self, camera: Camera, visibility: float) -> None:
        if self.shaft is not None and self.in_transit:
            lower_edge = self.shaft.origins[0][1] + self.floors[0].height * self.tile_map.tile_size
            draw_lift_background(camera, self.shaft.bottom[0], lower_edge,
                                 self.shaft.origins[1][1], visibility)

    def lift_platform_alpha(self, player: Player) -> int:
        if self.shaft is None:
            return 0
        if self.in_transit:
            return 255
        dock = self.shaft.docks[self.floor]
        local = self.tile_map.position_for_tile(dock.tile)
        if self.vision_enabled and not self.on_lift(player) and not self.vision.is_explored(*local):
            return 0
        pose = self.motion.devices[self.shaft.device_id].pose
        proximity = max(0.0, 1.0 - 2.0 * abs(pose - self.floor))
        return round(255 * proximity * proximity * (3 - 2 * proximity))

    def draw_lift_platform(self, camera: Camera, player: Player) -> None:
        alpha = self.lift_platform_alpha(player)
        if alpha == 0:
            return
        lift = self.motion.devices[self.shaft.device_id]
        draw_lift_platform(camera, self.shaft.position(lift.pose), self.tile_map.tile_size, alpha=alpha)

    @staticmethod
    def _draw_passage(passage: Passage, pose: float, camera: Camera,
                      layer: WorldLayer, art: str, powered: bool) -> None:
        left, right, bottom, top = passage.bounds
        x, y = (left + right) / 2, (bottom + top) / 2
        sx, sy = camera.world_to_screen(x, y)
        depth = top - bottom
        view = camera if isinstance(camera, PerspectiveView) else None
        model = LabModel(sx, sy, 1, view)
        extension = min(1.0, pose / passage.lower) if passage.lower > 0 else 1.0
        if not powered:
            extension = 0.0
        if passage.kind == "bridge":
            draw_transfer_deck(model, right - left, depth, extension, art)
            return
        passable = powered and passage.is_open(pose)
        draw_shutter_threshold(model, depth, passable)
        layer.add(bottom, draw_fire_shutter, model, depth, extension)
        if not passable:
            layer.gate_occluders.append(Occluder((x - 7, x + 7, bottom, top), 44 * (1 - extension)))
