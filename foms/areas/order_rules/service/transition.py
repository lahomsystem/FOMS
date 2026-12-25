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
    _AXIS_WRITERS,
    _SIDEFX_SOURCE_DOMAIN,
    _axis_value,
    _changed_families,
    get_command,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.final_drawing_gate import DRAWING_GATED_COMMANDS, handover_block
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Order, OrderEvent


@dataclass(frozen=True)
class TransitionResult:
    """:func:`transition_order` 반환값.

    Attributes:
        mutation: 하위 :class:`~foms.services.orders.revision.MutationResult`
            (body/headers/read_receipt_id/replayed).
        axes_before: 전이 직전 canonical 축 snapshot(replay 면 None).
        axes_after: 전이 직후 canonical 축(replay 면 None).
        event_type: 기록된 legacy ``OrderEvent`` type(replay 면 None).
        event_id: 기록된 ``OrderEvent.id`` (replay 면 None).
        outbox_id: enqueue 된 outbox 행 id(replay 면 None).
        replayed: idempotency replay(전이/event/outbox 미수행)면 True.
    """

    mutation: MutationResult
    axes_before: Optional[OrderStateAxes]
    axes_after: Optional[OrderStateAxes]
    event_type: Optional[str]
    event_id: Optional[int]
    outbox_id: Optional[int]
    replayed: bool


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
    """order 를 registry command 로 원자 전이한다(상태 변경의 유일한 경로).

    한 transaction 안에서 (1) registry 조회, (2) target/expected-from 정합 검증,
    (3) row lock 아래 actual-before snapshot + expected-from 재확인, (4) axis canonical
    write + legacy projection 재계산, (5) legacy ``OrderEvent`` parity 기록, (6) 같은 tx
    outbox enqueue, (7) version bump + receipt 를 수행한다. ``session.commit()`` 은
    **호출자가 소유**한다(REV-00 규약) — 어떤 단계라도 실패하면 호출자 rollback 으로 전이·
    event·outbox 가 함께 사라진다(원자성).

    Args:
        session: business transaction 세션(호출자 소유, 커밋 미수행).
        command_id: registry command 식별자. 미등록이면 거부.
        order_id: 전이 대상 Order id(단건 FOR UPDATE lock).
        actor_user_id: 요청 actor(receipt 소유자·event/outbox author).
        expected_from: caller 가 본 현재 axis 값(actual 과 불일치 시 STAGE_CONFLICT).
        target_value: 목표 axis 값(command.to_values 안이어야 함).
        scope_hash: 요청 scope sha256 hex(receipt 저장).
        request_hash: 요청 payload sha256 hex(same-key/different-hash 감지).
        expected_version: If-Match mutation_version. None 이면 precondition 없음.
        idempotency_key: UUID 문자열(≤64자) 또는 None. 같은 key replay 는 전이/event/
            outbox 없이 저장된 응답을 돌려준다.
        reason: 전이 사유(hold/emergency override 등 payload 에 보존).
        source_screen: 요청 화면(event payload 에 보존, 선택).
        emergency_override: True 면 from_values 인접성 검사를 건너뛴다(비인접 전이).
            reason 필수. role(ADMIN/MANAGER) 검증은 하류 endpoint 몫이다.
        drawing_gate_waived: 관리자가 도면 게이트(DRAWING_STATUS)를 실제로 뚫었을 때만 True.
            False 면 CUSTOMER_CONFIRM·PRODUCTION_START 를 잠금 아래에서 도면 게이트로 다시 본다.
        now: 테스트용 시각 주입(기본 now_utc_naive()).

    Returns:
        :class:`TransitionResult`.

    Raises:
        UnknownTransitionCommandError: 미등록 command_id(422).
        InvalidTransitionError: target 이 to_values 밖·비인접인데 override 아님·override
            인데 reason 누락(409).
        StageConflictError: actual axis 값이 expected_from 과 불일치(409, 상태 불변).
        RevisionConflictError: If-Match(mutation_version) 불일치(409, helper 가 던짐).
        DraftNotPromotedError: 대상이 아직 승격하지 않은 ERP 초안(409 ``DRAFT_NOT_PROMOTED``).
        ItemsConstructionOpenError: 남은 제품 시공이 있는데 본 흐름 CS · 완료 목표(409, 뚫기 불가).
    """
    command = get_command(command_id)
    now = now or now_utc_naive()

    if target_value not in command.to_values:
        raise InvalidTransitionError(
            f"{command_id}: target {target_value!r} not in {command.to_values}."
        )
    if emergency_override:
        if not reason:
            raise InvalidTransitionError(
                f"{command_id}: emergency_override requires a reason."
            )
    elif expected_from not in command.from_values:
        raise InvalidTransitionError(
            f"{command_id}: not allowed from {expected_from!r} "
            f"(allowed={command.from_values}); use emergency_override for non-adjacent."
        )

    writer = _AXIS_WRITERS[command.axis]
    captured: Dict[str, Any] = {}

    def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
        """row lock 아래에서 전이 본체를 수행하고 changed cache family 를 돌려준다."""
        order = orders[0]
        # 0) 승격 전 초안은 어떤 축으로도 전이하지 않는다(숨은 주문 방지, draft_guard — 409).
        ensure_order_promoted(order)

        # 1) actual-before snapshot + expected-from 재확인(lock 아래라 race-free).
        axes_before = read_state_axes(order)
        actual_from = _axis_value(axes_before, command.axis)
        if actual_from != expected_from:
            raise StageConflictError(command.axis, expected_from, actual_from)
        if command_id in DRAWING_GATED_COMMANDS and not drawing_gate_waived:
            if (block := handover_block(order)) is not None:
                raise DrawingGateBlockedError(block.reason, block.code)
        if command.axis == AXIS_MAIN and (items_block := items_gate_message(order.structured_data, actual_from, target_value)):
            raise ItemsConstructionOpenError(items_block, order_id=order.id)  # 관리자 뚫기로도 못 넘는다

        # 2) axis canonical write(copy.deepcopy + flag_modified) + legacy projection 재계산.
        sd = copy.deepcopy(order.structured_data or {})
        writer(sd, order, target_value, actor_user_id=actor_user_id, now=now, reason=reason)
        release_on_stage_exit(sess, order.id, sd, from_stage=actual_from, to_stage=target_value, user_id=actor_user_id)  # 생산 밖이면 [수정 시작] 표시도 같은 사본에서 지움(2026-11-25 "둘 다")
        order.structured_data = sd
        flag_modified(order, "structured_data")
        axes_after = read_state_axes(order)
        projection = legacy_status_projection(axes_after)
        if projection:
            order.status = projection

        # 3) legacy OrderEvent parity — before/after 로 registry 지정 event 를 append.
        event = OrderEvent(
            order_id=order.id,
            event_type=command.event_type,
            payload={
                "command": command_id,
                "axis": command.axis,
                "from": actual_from,
                "to": target_value,
                "reason": reason,
                "source_screen": source_screen,
                "emergency_override": emergency_override,
            },
            created_by_user_id=actor_user_id,
            created_at=now,
        )
        sess.add(event)
        sess.flush()  # event.id 확보(outbox FK 참조)

        # 4) 같은 tx outbox enqueue — ORDER_EVENT source 로 one-of FK 매트릭스 만족.
        outbox_row = enqueue_side_effect(
            sess,
            source_domain=_SIDEFX_SOURCE_DOMAIN,
            source_id=event.id,
            effect_type=command.effect_type,
            payload={
                "order_id": order.id,
                "command": command_id,
                "axis": command.axis,
                "from": actual_from,
                "to": target_value,
            },
            dedupe_key=f"{command.effect_type}:{event.id}",
            now=now,
        )

        captured["axes_before"] = axes_before
        captured["axes_after"] = axes_after
        captured["event_id"] = event.id
        captured["outbox_id"] = outbox_row.id
        return {
            order.id: _changed_families(
                order.id, command.axis, actual_from, target_value, command.extra_families
            )
        }

    result = execute_order_mutation(
        session,
        actor_user_id=actor_user_id,
        policy_id=command.policy_id,
        order_ids=[order_id],
        expected_versions=({order_id: expected_version} if expected_version is not None else None),
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=_mutate,
        idempotency_key=idempotency_key,
        now=now,
    )

    return TransitionResult(
        mutation=result,
        axes_before=captured.get("axes_before"),
        axes_after=captured.get("axes_after"),
        event_type=None if result.replayed else command.event_type,
        event_id=captured.get("event_id"),
        outbox_id=captured.get("outbox_id"),
        replayed=result.replayed,
    )
