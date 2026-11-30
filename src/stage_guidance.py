"""Player-facing objectives derived from the current puzzle state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from entities.clone import CloneState

if TYPE_CHECKING:
    from entities.player import Player
    from stages.motion_stage import MotionStage, Passage


@dataclass(frozen=True)
class Objective:
    title: str
    detail: str


def _echo_objective(stage: MotionStage, title: str, plate_location: str) -> Objective:
    clone = stage.echo.clone
    if clone is not None and clone.clone_state is CloneState.CHASE:
        return Objective(title, "Backspace로 각성한 분신을 지운 뒤, 압력판에서 Space+Enter를 누르세요.")
    if clone is not None and not clone.replay_finished:
        return Objective(title, "분신이 이전 라운드를 재생하고 있어요. 압력판에 닿을 때까지 기다리세요.")
    return Objective(title, f"{plate_location} 파란 압력판에 서서 Space+Enter로 새 라운드를 시작하세요.")


def _bridge(stage: MotionStage, player: Player, source: str) -> Objective | None:
    passage = next((passage for passage in stage.passages
                    if passage.kind == "bridge" and passage.device_id == source), None)
    device = stage.motion.devices[source]
    if passage is None or player.x >= passage.bounds[1]:
        return None
    aligned = passage.is_open(device.pose)
    if device.pattern is None and aligned:
        if not stage.echo_latch_open(passage):
            return _echo_objective(stage, "분신에게 이송 발판 잠금을 맡기세요", "이송기 왼쪽 아래의")
        return Objective("이어진 발판을 건너세요", "움직임을 꺼낸 장치는 그 위치에 멈춰요.")
    if device.pattern is None:
        return Objective("이송기의 움직임을 다시 연결하세요",
                         "발판이 어긋난 곳에 멈췄어요. 이송기에서 F로 연결한 뒤 맞닿을 때까지 기다리세요.")
    if stage.motion.carried is not None:
        return Objective("휴대 중인 움직임을 빈 장치에 넣으세요",
                         "한 번에 하나의 움직임을 들고 다닐 수 있어요.")
    nearby = stage.nearby_control(player)
    if nearby is None or nearby.device_id != source:
        return Objective("이송기에서 움직임을 가져오세요",
                         "움직임을 다른 장치에 옮겨 길을 열어요. 방향키로 오른쪽 이송기까지 가세요.")
    detail = ("발판이 맞닿았어요. 지금 F를 눌러 움직임을 꺼내는 작업을 여세요." if aligned else
              "옆 통로의 발판이 맞닿을 때까지 기다렸다가 F를 누르세요.")
    return Objective("통로가 이어지는 순간을 잡으세요", detail)


def _return_for_motion() -> Objective:
    return Objective("이송기로 돌아가 움직임을 가져오세요",
                     "빈 장치를 가동하려면 휴대 중인 움직임이 필요해요. 통로가 이어질 때 돌아가세요.")


def current_objective(number: int, stage: MotionStage, player: Player) -> Objective:
    if stage.failure_reason is not None:
        return Objective("스테이지를 다시 시작합니다", stage.failure_reason)
    if stage.on_stairs or stage.in_transit:
        return Objective("층을 이동하고 있어요", stage.control_hint(player))
    if stage.has_key and stage.exit_unlocked:
        detail = ("물이 차기 전에 높은 발판으로 돌아가 문으로 가세요." if number == 3 else
                  "열쇠로 출구가 열렸어요. 열린 문을 통과하세요.")
        return Objective("출구로 이동하세요", detail)
    if number == 1 and "gate" in stage.motion.devices:
        gate = next(passage for passage in stage.passages if passage.kind == "shutter")
        if player.x >= gate.bounds[1]:
            return Objective("출입 열쇠를 찾으세요", "셔터 너머 오른쪽 방에서 열쇠를 찾으세요.")
        bridge = _bridge(stage, player, "source")
        if bridge is not None:
            return bridge
        device = stage.motion.devices["gate"]
        if device.pattern is not None or gate.is_open(device.pose):
            if not stage.echo_latch_open(gate):
                return _echo_objective(stage, "분신으로 방화 셔터의 잠금을 푸세요", "빨간 조작대 아래쪽의")
            detail = ("분신이 판을 누르고 있고 셔터가 열렸어요. 지금 건너세요." if stage.passage_open(gate) else
                      "셔터 앞에서 문이 올라갈 때까지 기다리세요.")
            return Objective("방화 셔터를 통과하세요", detail)
        if stage.motion.carried is None:
            return _return_for_motion()
        return Objective("방화 셔터에 움직임을 연결하세요",
                         "빨간 조작대에서 F로 연결 작업을 열면 같은 움직임으로 셔터를 열 수 있어요.")
    if number == 2 and stage.shaft is not None:
        if stage.floor == 1:
            if stage.has_key:
                return Objective("반대편 계단으로 내려가세요", "왼쪽 방의 계단을 지나 1층 출구로 돌아가세요.")
            return Objective("출입 열쇠를 찾으세요", "2층 왼쪽 방의 열쇠를 얻고 같은 방의 계단으로 내려가세요.")
        bridge = _bridge(stage, player, "rail")
        if bridge is not None:
            return bridge
        if stage.motion.devices[stage.shaft.device_id].pattern is None:
            if stage.motion.carried is None:
                return _return_for_motion()
            return Objective("화물 리프트를 가동하세요", "파란 조작대에서 F로 연결 작업을 열어 이송기 움직임을 넣으세요.")
        return Objective("화물 리프트를 타고 2층으로 가세요", "오른쪽 방 위쪽 승강장에서 발판이 내리면 올라타세요.")
    if number == 3 and stage.flood is not None:
        valve = stage.motion.devices[stage.flood.device_id]
        if stage.floor != stage.flood.floor:
            bridge = _bridge(stage, player, "conveyor")
            if bridge is not None:
                return bridge
            if valve.pattern is not None:
                return Objective("계단을 통해 냉각실 1층으로 가세요", "오른쪽 계단 아래의 높은 발판에서 수위를 확인하세요.")
            if stage.motion.carried is not None:
                return Objective("배수 밸브에 움직임을 연결하세요", "밸브를 가동하면 1층 바닥의 물이 주기적으로 빠져요.")
            if stage.motion.devices["conveyor"].pattern is not None:
                return _return_for_motion()
            return Objective("밸브에 넣을 움직임을 확보하세요", "보관해 둔 움직임을 회수하거나 왕복 펌프에서 꺼내세요.")
        if valve.pattern is None:
            return Objective("2층에서 배수 밸브를 가동하세요", "계단으로 돌아가 밸브에 움직임을 넣으세요.")
        floating = stage.flood.floats[0][0]
        if player.x >= floating.bounds[1]:
            return Objective("출입 열쇠를 찾으세요", "물이 빠질 때 낮은 바닥의 열쇠를 챙기고 높은 발판으로 돌아오세요.")
        if player.x >= floating.bounds[0] - stage.tile_map.tile_size * 2:
            detail = ("부유 발판이 떠올랐어요. 지금 건너세요." if stage.passage_open(floating) else
                      "높은 발판에서 기다리세요. 물이 차면 주황색 발판이 떠올라요.")
            return Objective("부유 발판으로 마지막 통로를 건너세요", detail)
        detail = ("물이 빠졌어요. 다음 높은 발판까지 건너세요." if valve.pose >= stage.flood.dry_pose else
                  "높은 발판에서 배수를 기다리세요. 배수 시간이 짧으면 북쪽 통로가 가까워요.")
        return Objective("수위에 맞춰 냉각실을 건너세요", detail)
    return Objective(stage.hint, stage.control_hint(player))
