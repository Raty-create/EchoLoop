"""A stage built around transferable device motion."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pico2d

from camera import Camera
from entities.player import Player
from lab_depth import LabDepthRoom, LabModel
from perspective import PerspectiveView
from player_vision import PlayerVision
from point_light import Occluder
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.motion import LOGIC_FPS, MotionDevice, MotionNetwork, MotionPattern, MotionStep
from world_layer import WorldLayer


def overlaps(a: AABB, b: AABB) -> bool:
    return a[0] < b[1] and a[1] > b[0] and a[2] < b[3] and a[3] > b[2]


def area(tile_map: TileMap, tiles: list[int]) -> AABB:
    x, row, width, height = tiles
    left, _, _, top = tile_map.bounds_for_tile((x, row))
    return left, left + width * tile_map.tile_size, top - height * tile_map.tile_size, top


@dataclass(frozen=True)
class Control:
    name: str
    tile: tuple[int, int]
    device_id: str
    floor: int


@dataclass(frozen=True)
class Passage:
    kind: str
    bounds: AABB
    device_id: str
    lower: float
    upper: float
    floor: int

    def is_open(self, pose: float) -> bool:
        return self.lower <= pose <= self.upper


@dataclass(frozen=True)
class Portal:
    floor: int
    tile: tuple[int, int]
    destination: int
    arrival: tuple[int, int]
    lift: str | None = None


class MotionStage(Stage1):
    """Use the same timing pattern to drive different kinds of traversal."""

    @classmethod
    def from_file(cls, path: Path, size: int, style: int, tint: tuple[int, int, int]) -> MotionStage:
        return cls(json.loads(path.read_text(encoding="utf-8")), size, style, tint)

    def __init__(self, spec: dict, size: int, style: int, tint: tuple[int, int, int]) -> None:
        self._layout = spec, size, style, tint
        rows = spec["floors"] if "floors" in spec else (spec["rows"],)
        self.floors = tuple(TileMap(layout, size, TileMap.LAB_TILESET_PATH, require_goal=False)
                            for layout in rows)
        for tile_map in self.floors:
            tile_map.zone_style = style
            tile_map.environment_tint = tint
        self.floor = spec.get("start_floor", 0)
        super().__init__(self.floors[self.floor])
        self._views = {self.floor: (self.vision, self.lab_depth)}
        self._floor_keys = {index: set() for index in range(len(self.floors))}
        self.collected_keys = self._floor_keys[self.floor]
        self._key_count = sum(len(floor.key_locations) for floor in self.floors)
        self.failure_reason: str | None = None
        self._failure_ticks = 0
        self._ride: Portal | None = None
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
        self._controls = tuple(Control(item["name"], tuple(item["tile"]), item["device"], item.get("floor", 0))
                              for item in spec["controls"])
        self._passages = tuple(
            Passage(item["kind"], area(self.floors[item.get("floor", 0)], item["area"]),
                    item["device"], *item["open"], item.get("floor", 0)) for item in spec["passages"]
        )
        self.portals = tuple(Portal(item["floor"], tuple(item["tile"]), item["destination"],
                                    tuple(item["arrival"]), item.get("lift")) for item in spec.get("portals", ()))

    def fresh(self) -> MotionStage:
        stage = type(self)(*self._layout)
        stage.vision_enabled = self.vision_enabled
        return stage

    @property
    def carried_name(self) -> str:
        return self.motion.carried.name if self.motion.carried is not None else "빈 슬롯"

    @property
    def controls(self) -> tuple[Control, ...]:
        return tuple(control for control in self._controls if control.floor == self.floor)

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
    def exit_unlocked(self) -> bool:
        return self.tile_map.exit_position is not None and self.has_key

    def nearby_portal(self, player: Player) -> Portal | None:
        return next((portal for portal in self.portals if portal.floor == self.floor
                     and player.overlaps(self.tile_map.interaction_bounds(portal.tile))), None)

    def use_portal(self, player: Player) -> bool:
        portal = self.nearby_portal(player)
        if portal is None or self.failure_reason is not None or self.in_transit:
            return False
        if portal.lift is not None:
            lift = self.motion.devices[portal.lift]
            if lift.pattern is not None and self._lift_at_floor(lift.pose, portal.floor):
                self._ride = portal
                return True
            return False
        self._enter_floor(player, portal)
        return True

    @staticmethod
    def _lift_at_floor(pose: float, floor: int) -> bool:
        return pose <= 0.06 if floor == 0 else pose >= 0.94

    def _enter_floor(self, player: Player, portal: Portal) -> None:
        self.floor = portal.destination
        self.tile_map = self.floors[self.floor]
        self.collected_keys = self._floor_keys[self.floor]
        if self.floor not in self._views:
            self._views[self.floor] = PlayerVision(self.tile_map), LabDepthRoom(self.tile_map)
        self.vision, self.lab_depth = self._views[self.floor]
        x, y = self.tile_map.position_for_tile(portal.arrival)
        size = self.tile_map.tile_size
        player.enter_map(x, y - player.SPRITE_FOOT_OFFSET, self.tile_map.width * size, self.tile_map.height * size)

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

    def control_hint(self, player: Player) -> str:
        if self.failure_reason is not None:
            return self.failure_reason
        if self._ride is not None:
            return f"화물 리프트 · {self._ride.destination + 1}층으로 이동 중"
        portal = self.nearby_portal(player)
        if portal is not None:
            if portal.lift is not None:
                lift = self.motion.devices[portal.lift]
                if lift.pattern is None:
                    return "화물 리프트 · 패턴을 연결하세요"
                if not self._lift_at_floor(lift.pose, portal.floor):
                    return "화물 리프트가 이 층에 도착할 때까지 기다리세요"
            return f"F · {portal.destination + 1}층으로 이동"
        control = self.nearby_control(player)
        if control is None:
            return self.floor_hints[self.floor] if not self.exit_unlocked else "열린 출구를 통과하세요"
        device = self.motion.devices[control.device_id]
        carried = self.motion.carried
        if device.pattern is None:
            if carried is None:
                return f"{control.name} · 연결부 비어 있음"
            target = carried.steps[0].target
            direction = "열림 방향" if target > device.pose else "닫힘 방향" if target < device.pose else "현재 위치"
            holds = " / ".join(f"{step.hold_ticks / LOGIC_FPS:.2g}초" for step in carried.steps)
            return f"Space 연결 · {control.name} · 첫 동작 {direction} · 정지 {holds}"
        if carried is not None:
            return f"{control.name} · 휴대 중인 패턴을 빈 장치에 연결하세요"
        return f"Space 추출 · {control.name} · {device.pattern.name}"

    def preview_pattern(self, player: Player) -> MotionPattern | None:
        control = self.nearby_control(player)
        if self.motion.carried is not None:
            return self.motion.carried
        return self.motion.devices[control.device_id].pattern if control is not None else None

    def interact(self, player: Player) -> bool:
        control = self.nearby_control(player)
        if self.failure_reason is not None or self.in_transit or control is None or any(
            passage.device_id == control.device_id and passage.kind != "shutter"
            and player.overlaps(passage.bounds) for passage in self.passages
        ):
            return False
        return self.motion.transfer(control.device_id)

    def blocked_passages(self) -> tuple[Passage, ...]:
        return tuple(passage for passage in self.passages
                     if not passage.is_open(self.motion.devices[passage.device_id].pose))

    def intersects_solid(self, bounds: AABB) -> bool:
        return self.tile_map.intersects_solid(bounds) or any(
            overlaps(bounds, passage.bounds) for passage in self.blocked_passages()
        )

    def _vision_barriers(self) -> tuple[AABB, ...]:
        return tuple(passage.bounds for passage in self.blocked_passages() if passage.kind == "shutter")

    def update(self, player: Player, delta_time: float = 1 / LOGIC_FPS) -> None:
        if self.failure_reason is not None:
            self._failure_ticks = max(0, self._failure_ticks - 1)
            return
        wet = tuple(passage for passage in self.passages if passage.kind in ("channel", "float"))
        for device_id, device in self.motion.devices.items():
            affected = tuple(passage for passage in self.passages
                             if passage.device_id == device_id and passage not in wet
                             and player.overlaps(passage.bounds))
            device.tick(lambda pose: any(not passage.is_open(pose) for passage in affected))
        if self._ride is not None:
            ride = self._ride
            if self._lift_at_floor(self.motion.devices[ride.lift].pose, ride.destination):
                self._ride = None
                self._enter_floor(player, ride)
        if any(not passage.is_open(self.motion.devices[passage.device_id].pose)
               and player.overlaps(passage.bounds) for passage in wet):
            self.failure_reason = "수위가 바뀌었습니다 · 안전 발판에서 다음 주기를 기다리세요"
            self._failure_ticks = 44
            player.set_dead()
            return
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

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        super().draw(camera, layer)
        for passage in self.passages:
            pose = self.motion.devices[passage.device_id].pose
            self._draw_passage(passage, pose, camera, layer)
        for portal in self.portals:
            if portal.floor == self.floor:
                x, y = self.tile_map.position_for_tile(portal.tile)
                sx, sy = camera.world_to_screen(x, y) if camera else (x, y)
                available = portal.lift is None or self._lift_at_floor(
                    self.motion.devices[portal.lift].pose, portal.floor)
                fill = (61, 80, 91) if available else (26, 34, 44)
                rail = (149, 204, 207) if available else (117, 89, 71)
                pico2d.draw_rectangle(sx - 16, sy - 16, sx + 16, sy + 16, *fill, filled=True)
                for offset in (-10, -5, 0, 5, 10):
                    pico2d.draw_rectangle(sx - 12, sy + offset, sx + 12, sy + offset, *rail)
        for control in self.controls:
            device = self.motion.devices[control.device_id]
            x, y = self.tile_map.position_for_tile(control.tile)
            sx, sy = camera.world_to_screen(x, y) if camera else (x, y)
            args = sx, sy, device, camera if isinstance(camera, PerspectiveView) else None
            if layer:
                layer.add(y, self._draw_control, *args)
            else:
                self._draw_control(*args)

    @staticmethod
    def _draw_control(x: float, y: float, device: MotionDevice, view: PerspectiveView | None) -> None:
        model = LabModel(x, y, 1, view)
        active = (123, 225, 196) if device.pattern else (214, 177, 110)
        model.block(-14, -9, 14, 9, 0, 17, (48, 63, 67), (33, 44, 47), (38, 50, 54))
        model.panel(-10, 10, 5, 14, -9.2, active)
        model.panel(-9, -9 + 18 * device.pose, 1.5, 3.5, -9.3, active)

    @staticmethod
    def _draw_passage(passage: Passage, pose: float, camera: Camera | None,
                      layer: WorldLayer | None) -> None:
        left, right, bottom, top = passage.bounds
        x, y = (left + right) / 2, (bottom + top) / 2
        sx, sy = camera.world_to_screen(x, y) if camera else (x, y)
        w, h = (right - left) / 2, (top - bottom) / 2
        if passage.kind == "shutter":
            view = camera if isinstance(camera, PerspectiveView) else None
            model = LabModel(sx, sy, 1, view)
            args = (-w, -h, w, h, 44 * pose, 44 * pose + 26,
                    (137, 151, 150), (92, 107, 111), (57, 68, 77))
            if layer:
                layer.add(bottom, model.block, *args)
                if not passage.is_open(pose):
                    layer.gate_occluders.append(Occluder(passage.bounds, 44 * (1 - pose) + 26))
            else:
                model.block(*args)
            return
        open_now = passage.is_open(pose)
        color = (63, 89, 94) if open_now else (18, 35, 51)
        if passage.kind in ("channel", "float"):
            color = (22, round(58 + 35 * (1 - pose)), round(73 + 56 * (1 - pose)))
        pico2d.draw_rectangle(sx - w, sy - h, sx + w, sy + h, *color, filled=True)
        if passage.kind == "bridge":
            pico2d.draw_rectangle(sx - w, sy - h + 3, sx - w + 2 * w * pose, sy + h - 3,
                                  118, 152, 145, filled=True)
        elif open_now:
            pico2d.draw_rectangle(sx - w + 4, sy - h + 4, sx + w - 4, sy + h - 4,
                                  99, 140, 130, filled=True)
        line = (126, 192, 180) if open_now else (54, 106, 137)
        pico2d.draw_rectangle(sx - w + 2, sy - h + 2, sx + w - 2, sy + h - 2, *line)
