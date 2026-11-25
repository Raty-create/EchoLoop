"""Stage 1's movable drive shaft and perspective connections."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, dist, hypot, sin, sqrt

from camera import Camera
from entities.player import Player
from stages.stage1 import Stage1
from stages.tile_map import TileMap
from systems.collision import AABB, centered_bounds
from world_layer import WorldLayer


Point3 = tuple[float, float, float]


@dataclass(frozen=True)
class Socket:
    x: float
    y: float
    height: float

    @property
    def point(self) -> Point3:
        return self.x, self.y, self.height


class ObservationView:
    """Aim at the motor from a position interpolated between two camera mounts."""

    def __init__(self, motor: Socket, targets: tuple[Socket, Socket], blend: float) -> None:
        self.center = motor.point
        offsets = tuple(((motor.x - target.x) * 2.8, (motor.y - target.y) * 2.8) for target in targets)
        start, end = (atan2(y, x) for x, y in offsets)
        r0, r1 = (hypot(x, y) for x, y in offsets)
        angle = start + (end - start) * blend
        radius = r0 + (r1 - r0) * blend
        self.eye = (motor.x + cos(angle) * radius, motor.y + sin(angle) * radius,
                    motor.height + (motor.height - targets[0].height) * 2.8)
        x, y, z = (v - w for v, w in zip(self.center, self.eye))
        distance = sqrt(x*x + y*y + z*z)
        level = sqrt(x*x + y*y)
        self.forward = (x / distance, y / distance, z / distance)
        self.right = (y / level, -x / level, 0.0)
        self.up = (-x*z / (level * distance), -y*z / (level * distance), level / distance)

    def project(self, point: Point3) -> tuple[float, float]:
        x, y, z = (v - w for v, w in zip(point, self.eye))
        fx, fy, fz = self.forward
        depth = max(1, x*fx + y*fy + z*fz)
        ux, uy, uz = self.up
        return (x*self.right[0] + y*self.right[1]) / depth, (x*ux + y*uy + z*uz) / depth


class DrainageStage(Stage1):
    """Move the cart, align three sockets, then operate the connected machine."""

    CART_HALF_WIDTH = 12
    CART_HALF_HEIGHT = 9
    DOCK_TOLERANCE = 6
    ALIGNMENT_TOLERANCE = 0.017
    DRAIN_SECONDS = 1.0
    RIDE_SECONDS = 0.95
    LIFT_HEIGHT = 42
    MACHINE_NAMES = ("배수 펌프", "출구 승강기")

    def __init__(self, tile_map: TileMap) -> None:
        super().__init__(tile_map)
        self.motor = self._socket("J", 100)
        self.targets = self._socket("A", 26), self._socket("L", 26)
        self.cart_x, self.rail_y = self._socket("U", 63).point[:2]
        self.console = tile_map.position_for_tile(tile_map.key_position)
        self.docks = tuple((self.motor.x + target.x) / 2 for target in self.targets)
        self.water_tiles = tuple(tile_map._find_tiles("W"))
        self._water_bounds = tuple(tile_map.bounds_for_tile(tile) for tile in self.water_tiles)
        self.canal_x = min(bounds[0] for bounds in self._water_bounds), max(
            bounds[1] for bounds in self._water_bounds
        )
        # Leave enough dry rail for the player to stand on either end of the cart.
        self._wet_rail_stop = self.canal_x[0] - (
            self.CART_HALF_WIDTH + Player.COLLISION_WIDTH + self.DOCK_TOLERANCE + 2
        )
        self._machine_bounds = tuple(centered_bounds(s.x, s.y, width, height) for s, width, height in (
            (self.motor, 23, 20), (self.targets[0], 21, 15),
        ))
        self.connection: int | None = None
        self.observing = False
        self.view_index = 0
        self.view_blend = 0.0
        self.drain_time: float | None = None
        self.ride_time: float | None = None

    def _socket(self, marker: str, height: float) -> Socket:
        (tile,) = self.tile_map._find_tiles(marker)
        return Socket(*self.tile_map.position_for_tile(tile), height)

    @property
    def cart(self) -> Socket:
        return Socket(self.cart_x, self.rail_y, 63)

    @property
    def drained(self) -> bool:
        return self.drain_time is not None and self.drain_time >= self.DRAIN_SECONDS

    @property
    def drain_progress(self) -> float:
        return (self.drain_time or 0.0) / self.DRAIN_SECONDS

    @property
    def lift_height(self) -> float:
        t = (self.ride_time or 0.0) / self.RIDE_SECONDS
        return self.LIFT_HEIGHT * t*t*(3 - 2*t)

    @property
    def exit_unlocked(self) -> bool:
        return self.is_complete

    @staticmethod
    def _overlaps(a: AABB, b: AABB) -> bool:
        return a[0] < b[1] and a[1] > b[0] and a[2] < b[3] and a[3] > b[2]

    def _cart_bounds(self, x: float) -> AABB:
        return centered_bounds(x, self.rail_y, self.CART_HALF_WIDTH, self.CART_HALF_HEIGHT)

    def _terrain_blocks(self, bounds: AABB) -> bool:
        return (
            self.tile_map.intersects_solid(bounds)
            or (not self.drained and any(self._overlaps(bounds, water) for water in self._water_bounds))
            or any(self._overlaps(bounds, machine) for machine in self._machine_bounds)
        )

    def intersects_solid(self, bounds: AABB) -> bool:
        return self._terrain_blocks(bounds) or self._overlaps(bounds, self._cart_bounds(self.cart_x))

    def push_cart(self, player_bounds: AABB, dx: float, dy: float) -> bool:
        if dy or not self._overlaps(player_bounds, self._cart_bounds(self.cart_x)):
            return False
        next_x = self.cart_x + dx
        if (not self.docks[0] - 40 <= next_x <= self.docks[1] + 40
                or (not self.drained and next_x > self._wet_rail_stop)
                or self._terrain_blocks(player_bounds)
                or self._terrain_blocks(self._cart_bounds(next_x))):
            return False
        self.cart_x = next_x
        if self.connection is not None and not self.at_dock(self.connection):
            self.connection = None
        return True

    def at_dock(self, index: int) -> bool:
        return abs(self.cart_x - self.docks[index]) <= self.DOCK_TOLERANCE

    @property
    def observation(self) -> ObservationView:
        return ObservationView(self.motor, self.targets, self.view_blend)

    @property
    def aligned(self) -> bool:
        view = self.observation
        motor = view.project(self.motor.point)
        return self.at_dock(self.view_index) and all(
            dist(motor, view.project(socket.point)) <= self.ALIGNMENT_TOLERANCE
            for socket in (self.cart, self.targets[self.view_index])
        )

    def step_observation(self, delta_time: float) -> None:
        step = delta_time * 3.6
        offset = self.view_index - self.view_blend
        self.view_blend += max(-step, min(step, offset))

    def confirm_connection(self) -> bool:
        if not self.observing or not self.aligned:
            return False
        self.connection = self.view_index
        self.observing = False
        return True

    def interact(self, player: Player) -> None:
        if self.ride_time is not None or self.is_complete:
            return
        position = self.interaction_position(player)
        if position == self.console:
            self.observing = True
        elif position is not None:
            if self.connection == 0:
                self.drain_time = 0.0
            else:
                player.move_to(position[0], position[1] - player.SPRITE_FOOT_OFFSET)
                self.ride_time = 0.0

    def interaction_position(self, player: Player) -> tuple[float, float] | None:
        if self.ride_time is not None or self.is_complete:
            return None
        if player.overlaps(centered_bounds(*self.console, 23, 23)):
            return self.console
        if self.connection == 0 and self.drain_time is None:
            pump = self.targets[0]
            if player.overlaps(centered_bounds(pump.x, pump.y, 38, 32)):
                return pump.x, pump.y
        if self.connection == 1 and self.drained:
            lift = self.targets[1]
            if player.overlaps(centered_bounds(lift.x, lift.y, 9, 12)):
                return lift.x, lift.y
        return None

    def update(self, player: Player, delta_time: float = 1.0 / 60.0) -> None:
        self.tile_map.update(delta_time)
        if self.drain_time is not None:
            self.drain_time = min(self.DRAIN_SECONDS, self.drain_time + delta_time)
        if self.ride_time is not None:
            self.ride_time = min(self.RIDE_SECONDS, self.ride_time + delta_time)
            if self.ride_time == self.RIDE_SECONDS:
                self.is_complete = True
        self.tile_map.update_exit(self.exit_unlocked, delta_time)

    @property
    def guidance(self) -> str:
        if self.observing:
            if self.aligned:
                return "← →  시점 변경   ·   F  연결 확정   ·   Esc  돌아가기"
            if not self.at_dock(self.view_index):
                return "← →  시점 변경   ·   카트를 받침에 밀어 넣으세요   ·   Esc  돌아가기"
            return "← →  시점 변경   ·   접점이 겹칠 때 F   ·   Esc  돌아가기"
        if self.ride_time is not None:
            return "승강기로 출구에 올라갑니다"
        if self.drain_time is not None and not self.drained:
            return "배수 중  ·  물이 빠지면 새 레일이 드러납니다"
        if self.connection is not None:
            return ("펌프 옆에서 F로 배수" if self.connection == 0
                    else "승강기에 올라 F로 출구까지 이동")
        if self.drained:
            return "카트를 초록 받침까지 밀기   ·   관측대 F"
        return "카트를 파란 받침까지 밀기   ·   관측대 F"

    def draw(self, camera: Camera | None = None, layer: WorldLayer | None = None) -> None:
        from drainage_art import draw_room_equipment

        if self.lab_depth is not None:
            self.lab_depth.prepare(camera)
        self.tile_map.draw(key_collected=True, exit_unlocked=self.exit_unlocked, camera=camera,
                           layer=layer, lab_depth=self.lab_depth)
        draw_room_equipment(self, camera, layer)
