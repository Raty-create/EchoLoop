"""Player-facing objectives derived from the current puzzle state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from surface_geometry import Point

if TYPE_CHECKING:
    from entities.player import Player
    from stages.motion_stage import MotionStage, Passage


@dataclass(frozen=True)
class Objective:
    title: str
    detail: str
    target: Point | None = None


def _control(stage: MotionStage, device: str) -> Point | None:
    return next((stage.tile_map.position_for_tile(control.tile) for control in stage.controls
                 if control.device_id == device), None)


def _portal(stage: MotionStage, *, lift: bool = False) -> Point | None:
    return next((stage.tile_map.position_for_tile(portal.tile) for portal in stage.portals
                 if portal.floor == stage.floor and (portal.lift is not None) == lift), None)


def _exit(stage: MotionStage, detail: str = "열쇠로 출구가 열렸어요. 열린 문을 통과하세요.") -> Objective:
    tile = stage.tile_map.exit_position
    target = stage.tile_map.position_for_tile(tile) if tile is not None else None
    return Objective("출구로 이동하세요", detail, target)


def _key(stage: MotionStage, detail: str) -> Objective:
    tile = next(iter(stage.tile_map.key_locations), None)
    target = stage.tile_map.position_for_tile(tile) if tile is not None else None
    if target is not None and stage.vision_enabled and not stage.vision.is_visible(*target):
        target = None
    return Objective("출입 열쇠를 찾으세요", detail, target)


def _midpoint(passage: Passage) -> Point:
    left, right, bottom, top = passage.bounds
    return (left + right) / 2, (bottom + top) / 2


def _echo_objective(stage: MotionStage, passage: Passage, title: str) -> Objective:
    left, right, bottom, top = passage.echo_plate
    target = (left + right) / 2, (bottom + top) / 2
    clone = stage.echo.clone
    if stage.echo.start is not None:
        detail = "파란 압력판 위에서 Enter를 다시 누르세요. 처음 위치로 돌아가면 분신이 걸어가요."
    elif clone is not None and stage.echo.floor == stage.floor and not clone.replay_finished:
        detail = "분신이 녹화한 길을 따라가고 있어요. 압력판에 닿을 때까지 기다리세요."
    else:
        detail = "Enter로 녹화를 시작하고 파란 압력판까지 걸으세요. 분신만 판을 누를 수 있어요."
    return Objective(title, detail, target)


def _bridge(stage: MotionStage, player: Player, source: str) -> Objective | None:
    passage = next((passage for passage in stage.passages
                    if passage.kind == "bridge" and passage.device_id == source), None)
    device = stage.motion.devices[source]
    if passage is None or player.x >= passage.bounds[1]:
        return None
    aligned = passage.is_open(device.pose)
    if device.pattern is None and aligned:
        return Objective("이어진 발판을 건너세요", "움직임을 꺼낸 장치는 그 위치에 멈춰요.", _midpoint(passage))
    target = _control(stage, source)
    if device.pattern is None:
        return Objective("이송기의 움직임을 다시 연결하세요",
                         "발판이 어긋난 곳에 멈췄어요. 이송기에서 F로 연결한 뒤 맞닿을 때까지 기다리세요.", target)
    if stage.motion.carried is not None:
        return Objective("휴대 중인 움직임을 빈 장치에 넣으세요",
                         "한 번에 하나의 움직임을 들고 다닐 수 있어요.")
    nearby = stage.nearby_control(player)
    if nearby is None or nearby.device_id != source:
        return Objective("이송기에서 움직임을 가져오세요",
                         "움직임을 다른 장치에 옮겨 길을 열어요. 방향키로 초록색 표시까지 가세요.", target)
    detail = ("발판이 맞닿았어요. 지금 F를 눌러 움직임을 꺼내는 작업을 여세요." if aligned else
              "옆 통로의 발판이 맞닿을 때까지 기다렸다가 F를 누르세요.")
    return Objective("통로가 이어지는 순간을 잡으세요", detail, _midpoint(passage))


def _return_for_motion(stage: MotionStage, source: str) -> Objective:
    return Objective("이송기로 돌아가 움직임을 가져오세요",
                     "빈 장치를 가동하려면 휴대 중인 움직임이 필요해요. 통로가 이어질 때 돌아가세요.",
                     _control(stage, source))


def current_objective(number: int, stage: MotionStage, player: Player) -> Objective:
    if stage.failure_reason is not None:
        return Objective("스테이지를 다시 시작합니다", stage.failure_reason)
    if stage.on_stairs or stage.in_transit:
        return Objective("층을 이동하고 있어요", stage.control_hint(player))
    if stage.has_key and stage.exit_unlocked:
        detail = ("물이 차기 전에 높은 발판으로 돌아가 문으로 가세요." if number == 3 else
                  "열쇠로 출구가 열렸어요. 열린 문을 통과하세요.")
        return _exit(stage, detail)
    if number == 1 and "gate" in stage.motion.devices:
        gate = next(passage for passage in stage.passages if passage.kind == "shutter")
        if player.x >= gate.bounds[1]:
            return _key(stage, "셔터 너머 오른쪽 방에서 열쇠를 찾으세요.")
        bridge = _bridge(stage, player, "source")
        if bridge is not None:
            return bridge
        device = stage.motion.devices["gate"]
        if device.pattern is not None or gate.is_open(device.pose):
            if gate.echo_plate is not None and not stage.echo_latch_open(gate):
                return _echo_objective(stage, gate, "분신으로 방화 셔터의 잠금을 푸세요")
            detail = ("분신이 판을 누르고 있고 셔터가 열렸어요. 지금 건너세요." if stage.passage_open(gate) else
                      "셔터 앞에서 문이 올라갈 때까지 기다리세요.")
            return Objective("방화 셔터를 통과하세요", detail, _midpoint(gate))
        if stage.motion.carried is None:
            return _return_for_motion(stage, "source")
        return Objective("방화 셔터에 움직임을 연결하세요",
                         "빨간 조작대에서 F로 연결 작업을 열면 같은 움직임으로 셔터를 열 수 있어요.",
                         _control(stage, "gate"))
    if number == 2 and stage.shaft is not None:
        if stage.floor == 1:
            if stage.has_key:
                return Objective("반대편 계단으로 내려가세요", "왼쪽 방의 계단을 지나 1층 출구로 돌아가세요.", _portal(stage))
            gate = next((passage for passage in stage.passages if passage.kind == "echo_gate"), None)
            if gate is not None and player.x >= gate.bounds[0]:
                if not stage.passage_open(gate):
                    return _echo_objective(stage, gate, "분신으로 열쇠 보관실 격문을 여세요")
                return Objective("격문을 통과하세요", "분신이 판을 누르는 동안 왼쪽 보관실로 들어가세요.",
                                 _midpoint(gate))
            return _key(stage, "2층 왼쪽 방을 살펴보세요. 열쇠를 얻으면 같은 방의 계단으로 내려갈 수 있어요.")
        bridge = _bridge(stage, player, "rail")
        if bridge is not None:
            return bridge
        if stage.motion.devices[stage.shaft.device_id].pattern is None:
            if stage.motion.carried is None:
                return _return_for_motion(stage, "rail")
            return Objective("화물 리프트를 가동하세요", "파란 조작대에서 F로 연결 작업을 열어 이송기 움직임을 넣으세요.",
                             _control(stage, stage.shaft.device_id))
        return Objective("화물 리프트를 타고 2층으로 가세요", "표시된 승강장에서 발판이 내리면 올라타세요.",
                         _portal(stage, lift=True))
    if number == 3 and stage.flood is not None:
        valve = stage.motion.devices[stage.flood.device_id]
        if stage.floor != stage.flood.floor:
            bridge = _bridge(stage, player, "conveyor")
            if bridge is not None:
                return bridge
            if valve.pattern is not None:
                return Objective("계단을 통해 냉각실 1층으로 가세요", "아래층은 물이 오르내려요. 높은 발판에서 기다릴 수 있어요.",
                                 _portal(stage))
            if stage.motion.carried is not None:
                return Objective("배수 밸브에 움직임을 연결하세요", "밸브를 가동하면 1층 바닥의 물이 주기적으로 빠져요.",
                                 _control(stage, stage.flood.device_id))
            if stage.motion.devices["conveyor"].pattern is not None:
                return _return_for_motion(stage, "conveyor")
            return Objective("밸브에 넣을 움직임을 확보하세요", "보관해 둔 움직임을 회수하거나 왕복 펌프에서 꺼내세요.",
                             _control(stage, "pump"))
        if valve.pattern is None:
            return Objective("2층에서 배수 밸브를 가동하세요", "계단으로 돌아가 밸브에 움직임을 넣으세요.", _portal(stage))
        floating = stage.flood.floats[0][0]
        if player.x >= floating.bounds[1]:
            return _key(stage, "물이 빠질 때 낮은 바닥의 열쇠를 챙기고 높은 발판으로 돌아오세요.")
        if floating.echo_plate is not None:
            left, _, bottom, top = floating.echo_plate
            feet = player.y + player.SPRITE_FOOT_OFFSET
            if (player.x >= left - stage.tile_map.tile_size
                    and bottom - stage.tile_map.tile_size / 2 <= feet <= top + stage.tile_map.tile_size / 2
                    and not stage.echo_latch_open(floating)):
                return _echo_objective(stage, floating, "분신으로 부유 발판을 풀어 주세요")
        if player.x >= floating.bounds[0] - stage.tile_map.tile_size * 2:
            detail = ("부유 발판이 떠올랐어요. 지금 건너세요." if stage.passage_open(floating) else
                      "분신이 압력판을 밟았어요. 물이 차서 발판이 떠오르면 건너세요.")
            return Objective("부유 발판으로 마지막 통로를 건너세요", detail, _midpoint(floating))
        detail = ("물이 빠졌어요. 다음 높은 발판까지 건너세요." if valve.pose >= stage.flood.dry_pose else
                  "높은 발판에서 배수를 기다리세요. 배수 시간이 짧으면 북쪽 통로가 가까워요.")
        return Objective("수위에 맞춰 냉각실을 건너세요", detail)
    return Objective(stage.hint, stage.control_hint(player))
