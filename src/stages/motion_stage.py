"""A stage built around transferable device motion."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pico2d

from camera import Camera
from entities.player import Player
from lab_depth import LabModel
from perspective import PerspectiveView
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB
from systems.motion import MotionDevice, MotionNetwork, MotionPattern, MotionStep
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


@dataclass(frozen=True)
class Passage:
    kind: str
    bounds: AABB
    device_id: str
    lower: float
    upper: float

    def is_open(self, pose: float) -> bool:
        return self.lower <= pose <= self.upper


class MotionStage(Stage1):
    """Use the same timing pattern to drive different kinds of traversal."""

    @classmethod
    def from_file(cls, path: Path, size: int, style: int, tint: tuple[int, int, int]) -> MotionStage:
        return cls(json.loads(path.read_text(encoding="utf-8")), size, style, tint)

    def __init__(self, spec: dict, size: int, style: int, tint: tuple[int, int, int]) -> None:
        self._layout = spec, size, style, tint
        tile_map = TileMap(spec["rows"], size, TileMap.LAB_TILESET_PATH)
        tile_map.zone_style = style
        tile_map.environment_tint = tint
        super().__init__(tile_map)
        self.name = spec["name"]
        self.hint = spec["hint"]
        patterns = {
            key: MotionPattern(value["name"], tuple(MotionStep(*step) for step in value["steps"]))
            for key, value in spec["patterns"].items()
        }
        self.motion = MotionNetwork({
            key: MotionDevice(value["pose"], patterns[value["pattern"]] if "pattern" in value else None)
            for key, value in spec["devices"].items()
        })
        self.controls = tuple(Control(item["name"], tuple(item["tile"]), item["device"])
                              for item in spec["controls"])
        self.passages = tuple(Passage(item["kind"], area(tile_map, item["area"]), item["device"],
                                      *item["open"]) for item in spec["passages"])

    def fresh(self) -> MotionStage:
        stage = type(self)(*self._layout)
        stage.vision_enabled = self.vision_enabled
        return stage

    @property
    def carried_name(self) -> str:
        return self.motion.carried.name if self.motion.carried is not None else "빈 슬롯"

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
        control = self.nearby_control(player)
        if control is None:
            return self.hint if not self.exit_unlocked else "열린 출구를 통과하세요"
        device = self.motion.devices[control.device_id]
        carried = self.motion.carried
        if device.pattern is None:
            if carried is None:
                return f"{control.name} · 연결부 비어 있음"
            target = carried.steps[0].target
            direction = "열림 방향" if target > device.pose else "닫힘 방향" if target < device.pose else "현재 위치"
            holds = " / ".join(f"{step.hold_ticks / 60:g}초" for step in carried.steps)
            return f"Space 연결 · {control.name} · 첫 동작 {direction} · 정지 {holds}"
        if carried is not None:
            return f"{control.name} · 휴대 중인 패턴을 빈 장치에 연결하세요"
        return f"Space 추출 · {control.name} · {device.pattern.name}"

    def interact(self, player: Player) -> bool:
        control = self.nearby_control(player)
        if control is None or any(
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

    def update(self, player: Player, delta_time: float = 1 / 60) -> None:
        for device_id, device in self.motion.devices.items():
            affected = tuple(passage for passage in self.passages
                             if passage.device_id == device_id and player.overlaps(passage.bounds))
            device.tick(lambda pose: any(not passage.is_open(pose) for passage in affected))
        super().update(player, delta_time)

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        super().draw(camera, layer)
        for passage in self.passages:
            pose = self.motion.devices[passage.device_id].pose
            self._draw_passage(passage, pose, camera, layer)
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
            else:
                model.block(*args)
            return
        open_now = passage.is_open(pose)
        color = (63, 89, 94) if open_now else (18, 35, 51)
        pico2d.draw_rectangle(sx - w, sy - h, sx + w, sy + h, *color, filled=True)
        line = (126, 192, 180) if open_now else (54, 106, 137)
        pico2d.draw_rectangle(sx - w + 2, sy - h + 2, sx + w - 2, sy + h - 2, *line)
