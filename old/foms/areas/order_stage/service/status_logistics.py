"""단계를 바꿀 때 출고 상태를 함께 맞춘다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.logistics_overlay import close_logistics_before_main, completed_logistics_block
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.state_axes import read_logistics
from foms.areas.order_rules.service.transition import transition_order
from foms.areas.order_rules.service.transition_commands import TransitionError
from foms.areas.order_stage.service.admin_override import Answer
from foms.areas.order_stage.service.status_common import (
    request_hash_of,
    scope_hash_of,
    transition_error_response,
)


def apply_canonical_logistics(
    db: Any,
    order: Any,
    target: str,
    *,
    actor_user_id: Any,
    body: dict[str, Any],
    idempotency_key: str | None,
) -> Answer | None:
    """``SET_LOGISTICS_STATUS`` 전환을 실행한다(commit 은 부르는 쪽 몫).

    지금 값과 같으면 아무것도 하지 않는다 — 지방 보드는 출고일을 저장할 때마다 같은 값을 다시 보내서,
    그대로 두면 주문 기록이 쌓인다. 실패하면 세션을 되감고 거절을 돌려준다.

    Args:
        db: 업무 트랜잭션 세션.
        order: 대상 주문.
        target: 목표 물류 값(NONE 제외).
        actor_user_id: 요청한 사람(영수증 · 기록 작성자).
        body: 요청 본문(request_hash 계산).
        idempotency_key: 요청에서 꺼낸 열쇠. 일괄은 None 을 준다(묶음이 열쇠 하나를 나눠 쓰면 다른 주문의 답이 되풀이된다).

    Returns:
        성공이면 None, 실패면 ``(본문, 상태 번호)``.
    """
    current = read_logistics(order)
    if current == target:
        return None
    try:
        transition_order(
            db,
            command_id="SET_LOGISTICS_STATUS",
            order_id=order.id,
            actor_user_id=actor_user_id,
            expected_from=current,
            target_value=target,
            scope_hash=scope_hash_of("SET_LOGISTICS_STATUS", order.id),
            request_hash=request_hash_of(body),
            idempotency_key=idempotency_key,
        )
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    return None


def close_logistics_or_error(db: Any, order: Any, new_status: Any, *, actor_user_id: Any) -> Answer | None:
    """본 단계 쓰기 앞에서 물류 표시를 닫는다. 실패하면 되감고 ``(본문, 상태 번호)`` 를, 아니면 None."""
    try:
        close_logistics_before_main(db, order, new_status, actor_id=actor_user_id)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    return None


def completed_logistics_response(order: Any, code: Any) -> Answer | None:
    """완료된 주문에 물류 값을 찍는 쓰기면 ``(본문, 409)`` 를, 아니면 None 을 돌려준다."""
    body = completed_logistics_block(order, code)
    return None if body is None else (body, 409)
