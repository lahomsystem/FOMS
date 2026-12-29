"""명령 하나로 주문의 단계를 옮긴다."""

from __future__ import annotations

import copy
import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.draft_guard import ensure_order_promoted
from foms.areas.order_rules.service.items_construction_gate import items_gate_message
from foms.areas.order_rules.service.mutation import MutationResult, execute_order_mutation
from foms.areas.order_rules.service.state_axes import (
    AXIS_MAIN,
    OrderStateAxes,
    legacy_status_projection,
    read_state_axes,
)
from foms.areas.order_rules.service.transition_commands import (
    DrawingGateBlockedError,
    InvalidTransitionError,
    ItemsConstructionOpenError,
    StageConflictError,
    TransitionCommand,
    AXIS_WRITERS,
    SIDEFX_SOURCE_DOMAIN,
    axis_value,
    changed_families,
    get_command,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.gate import pass_hold_on_move
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.final_drawing_gate import DRAWING_GATED_COMMANDS, handover_block
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Order, OrderEvent


@dataclass(frozen=True)
class TransitionResult:
    """단계를 옮긴 결과. 같은 요청이 또 온 것이면 ``replayed`` 와 ``mutation`` 만 뜻이 있고 나머지는 None 이다.

    :ivar mutation: 주문을 고친 결과(본문 · 머리글 · 번호 · 또 온 요청인지).
    :ivar axes_before: 옮기기 전의 단계 · 출고 · 보류 상태.
    :ivar axes_after: 옮긴 뒤의 상태.
    :ivar event_type: 남긴 ``OrderEvent`` 의 이름.
    :ivar event_id: 남긴 ``OrderEvent`` 의 번호.
    :ivar outbox_id: 뒤따라 할 일의 번호.
    :ivar replayed: 같은 요청이 또 와서 아무것도 하지 않았으면 True.
    """

    mutation: MutationResult
    axes_before: Optional[OrderStateAxes]
    axes_after: Optional[OrderStateAxes]
    event_type: Optional[str]
    event_id: Optional[int]
    outbox_id: Optional[int]
    replayed: bool


@dataclass(frozen=True)
class _Move:
    """한 번의 단계 옮기기에 쓰는 값 묶음."""

    command: TransitionCommand
    actor_user_id: int
    expected_from: str
    target_value: str
    reason: Optional[str]
    source_screen: Optional[str]
    emergency_override: bool
    drawing_gate_waived: bool
    now: datetime.datetime


def _check_request(move: _Move) -> None:
    """목표와 출발 단계가 명령에 맞는지 본다. 주문은 아직 읽지 않는다."""
    command = move.command
    if move.target_value not in command.to_values:
        raise InvalidTransitionError(f"{command.command_id}: target {move.target_value!r} not in {command.to_values}.")
    if move.emergency_override:
        if not move.reason:
            raise InvalidTransitionError(f"{command.command_id}: emergency_override requires a reason.")
    elif move.expected_from not in command.from_values:
        raise InvalidTransitionError(
            f"{command.command_id}: not allowed from {move.expected_from!r} "
            f"(allowed={command.from_values}); use emergency_override for non-adjacent."
        )


def _check_gates(order: Order, move: _Move, actual_from: str) -> None:
    """잠근 주문을 옮겨도 되는지 본다. 남은 제품 시공은 관리자도 뚫지 못한다."""
    axis = move.command.axis
    if actual_from != move.expected_from:
        raise StageConflictError(axis, move.expected_from, actual_from)
    if move.command.command_id in DRAWING_GATED_COMMANDS and not move.drawing_gate_waived:
        block = handover_block(order)
        if block is not None:
            raise DrawingGateBlockedError(block.reason, block.code)
    if axis == AXIS_MAIN:
        items_block = items_gate_message(order.structured_data, actual_from, move.target_value)
        if items_block:
            raise ItemsConstructionOpenError(items_block, order_id=order.id)


def _write_axis(sess: Session, order: Order, move: _Move, actual_from: str) -> OrderStateAxes:
    """바꿀 값과 옛 상태 칸을 쓰고, 쓴 뒤의 상태를 돌려준다."""
    sd = copy.deepcopy(order.structured_data or {})
    write = AXIS_WRITERS[move.command.axis]
    write(sd, order, move.target_value, actor_user_id=move.actor_user_id, now=move.now, reason=move.reason)
    # 생산을 벗어나면 도면 [수정 시작] 표시도 같은 사본에서 지운다
    release_on_stage_exit(
        sess, order.id, sd, from_stage=actual_from, to_stage=move.target_value, user_id=move.actor_user_id
    )
    order.structured_data = sd
    flag_modified(order, "structured_data")
    axes_after = read_state_axes(order)
    projection = legacy_status_projection(axes_after)
    if projection:
        order.status = projection
    return axes_after


def _record_event(sess: Session, order: Order, move: _Move, actual_from: str) -> OrderEvent:
    """옮긴 기록을 남긴다. 바깥 일 상자가 이 번호를 가리키므로 바로 flush 한다."""
    event = OrderEvent(
        order_id=order.id,
        event_type=move.command.event_type,
        payload={
            "command": move.command.command_id,
            "axis": move.command.axis,
            "from": actual_from,
            "to": move.target_value,
            "reason": move.reason,
            "source_screen": move.source_screen,
            "emergency_override": move.emergency_override,
        },
        created_by_user_id=move.actor_user_id,
        created_at=move.now,
    )
    sess.add(event)
    sess.flush()
    return event


def _queue_effect(sess: Session, order: Order, move: _Move, actual_from: str, event: OrderEvent) -> int:
    """알림 같은 뒷일을 같은 트랜잭션의 바깥 일 상자에 넣고 그 줄 번호를 돌려준다."""
    effect_type = move.command.effect_type
    row = enqueue_side_effect(
        sess,
        source_domain=SIDEFX_SOURCE_DOMAIN,
        source_id=event.id,
        effect_type=effect_type,
        payload={
            "order_id": order.id,
            "command": move.command.command_id,
            "axis": move.command.axis,
            "from": actual_from,
            "to": move.target_value,
        },
        dedupe_key=f"{effect_type}:{event.id}",
        now=move.now,
    )
    return row.id


def _move_order(sess: Session, order: Order, move: _Move, captured: Dict[str, Any]) -> Mapping[int, List[str]]:
    """잠근 주문 하나를 옮기고 비울 캐시 갈래를 돌려준다. 앞뒤 축과 기록 번호는 ``captured`` 에 담는다."""
    ensure_order_promoted(order)
    command = move.command
    axes_before = read_state_axes(order)
    actual_from = axis_value(axes_before, command.axis)
    _check_gates(order, move, actual_from)
    # 보류를 풀며 문서를 고치므로 _write_axis 가 사본을 뜨기 전에 부른다
    pass_hold_on_move(sess, order, command.axis, command.command_id, (actual_from, move.target_value), move.actor_user_id)
    axes_after = _write_axis(sess, order, move, actual_from)
    event = _record_event(sess, order, move, actual_from)
    outbox_id = _queue_effect(sess, order, move, actual_from, event)
    captured.update(axes_before=axes_before, axes_after=axes_after, event_id=event.id, outbox_id=outbox_id)
    return {
        order.id: changed_families(order.id, command.axis, actual_from, move.target_value, command.extra_families)
    }


def transition_order(
    session: Session,
    *,
    command_id: str,
    order_id: int,
    actor_user_id: int,
    expected_from: str,
    target_value: str,
    scope_hash: str,
    request_hash: str,
    expected_version: Optional[int] = None,
    idempotency_key: Optional[str] = None,
    reason: Optional[str] = None,
    source_screen: Optional[str] = None,
    emergency_override: bool = False,
    drawing_gate_waived: bool = False,
    now: Optional[datetime.datetime] = None,
) -> TransitionResult:
    """주문 하나를 명령대로 옮긴다. 커밋은 부른 쪽이 하고, 실패하면 전이 · 기록 · 뒷일이 함께 사라진다.

    ``emergency_override`` 는 이웃하지 않은 단계로 넘기며 사유가 있어야 한다. 역할은 부른 쪽이 본다.
    ``drawing_gate_waived`` 는 관리자가 도면 문을 실제로 뚫었을 때만 참이다. 같은 ``idempotency_key`` 로
    다시 부르면 옮기지 않고 저장된 답을 돌려준다.
    """
    command = get_command(command_id)
    move = _Move(command, actor_user_id, expected_from, target_value, reason, source_screen,
                 emergency_override, drawing_gate_waived, now or now_utc_naive())
    _check_request(move)
    captured: Dict[str, Any] = {}
    result = execute_order_mutation(
        session,
        actor_user_id=actor_user_id,
        policy_id=command.policy_id,
        order_ids=[order_id],
        expected_versions=None if expected_version is None else {order_id: expected_version},
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=lambda sess, orders: _move_order(sess, orders[0], move, captured),
        idempotency_key=idempotency_key,
        now=move.now,
    )
    event_type = None if result.replayed else command.event_type
    return TransitionResult(result, captured.get("axes_before"), captured.get("axes_after"), event_type,
                            captured.get("event_id"), captured.get("outbox_id"), result.replayed)
