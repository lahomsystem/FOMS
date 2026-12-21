"""상태 쓰기 api 의 물류 값 처리(설계서 2026-12-21-board-logistics-transition).

보드 체크리스트 · 주문 목록이 보내는 물류 값(체크 = SCHEDULED, 해제 = MEASURED 등)을 상태 칸에 바로 쓰지
않고 ``SET_LOGISTICS_STATUS`` 전환으로 남긴다(주문 기록 LOGISTICS_STATUS_CHANGED · 버전 · 영수증).
본 단계 쓰기 앞에서는 남은 물류 표시를 먼저 닫는다. 판정은
:mod:`foms.services.orders.logistics_overlay` 한 곳에 있고, 여기는 응답 모양만 맞춘다.
``status.py`` 가 이미 커서 옆에 두고, ``status.py`` 가 다시 내보낸다.
"""

from __future__ import annotations

from typing import Any

from flask import jsonify

from foms.services.orders.logistics_overlay import (
    close_logistics_before_main,
    completed_logistics_block,
    should_canonicalize_logistics_status,
)
from foms.services.orders.order_transition_service import TransitionError, transition_order
from foms.services.orders.revision import RevisionError
from foms.services.orders.state_axes import read_logistics


def _status_helpers():
    """``status.py`` 의 요청 도우미(순환 import 를 피해 늦게 싣는다)."""
    from foms.api.orders import status as status_module

    return status_module


def apply_canonical_logistics(
    db: Any,
    order: Any,
    target: str,
    *,
    actor_user_id: Any,
    body: dict[str, Any],
    idempotency_key: str | None = None,
    use_request_key: bool = True,
):
    """``SET_LOGISTICS_STATUS`` 전환을 실행한다(commit 은 부르는 쪽 몫).

    지금 값과 같으면 아무것도 하지 않는다 — 지방 보드는 출고일을 저장할 때마다 같은 값을 다시 보내서,
    그대로 두면 주문 기록이 쌓인다. 실패하면 세션을 되감고 오류 응답 튜플을 돌려준다.

    Args:
        db: 업무 트랜잭션 세션.
        order: 대상 주문.
        target: 목표 물류 값(NONE 제외).
        actor_user_id: 요청한 사람(영수증 · 기록 작성자).
        body: 요청 본문(request_hash 계산).
        idempotency_key: 명시한 키. 없으면 ``use_request_key`` 일 때 헤더 · 본문에서 꺼낸다.
        use_request_key: False 면 키 없이 부른다(일괄 — 묶음이 키 하나를 나눠 쓰면 다른 주문이 재생된다).

    Returns:
        성공이면 None, 실패면 ``(json_response, status_code)``.
    """
    current = read_logistics(order)
    if current == target:
        return None
    helpers = _status_helpers()
    key = idempotency_key
    if key is None and use_request_key:
        key = helpers._idempotency_key(body)
    try:
        transition_order(
            db,
            command_id="SET_LOGISTICS_STATUS",
            order_id=order.id,
            actor_user_id=actor_user_id,
            expected_from=current,
            target_value=target,
            scope_hash=helpers._scope_hash("SET_LOGISTICS_STATUS", order.id),
            request_hash=helpers._request_hash(body),
            idempotency_key=key,
        )
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return helpers._transition_error_response(exc)
    return None


def close_logistics_or_error(db: Any, order: Any, new_status: Any, *, actor_user_id: Any):
    """본 단계 쓰기 앞에서 물류 표시를 닫는다. 실패하면 되감고 오류 응답 튜플을, 아니면 None."""
    try:
        close_logistics_before_main(db, order, new_status, actor_id=actor_user_id)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _status_helpers()._transition_error_response(exc)
    return None


def completed_logistics_response(order: Any, code: Any):
    """완료된 주문에 물류 값을 찍는 쓰기면 ``(json, 409)`` 를, 아니면 None 을 돌려준다."""
    body = completed_logistics_block(order, code)
    return None if body is None else (jsonify(body), 409)


__all__ = [
    "apply_canonical_logistics",
    "close_logistics_or_error",
    "completed_logistics_block",
    "completed_logistics_response",
    "should_canonicalize_logistics_status",
]
