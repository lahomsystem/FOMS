"""시공일 변경을 확인했다고 적는 주소."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from typing import Any

from flask import jsonify, request
from sqlalchemy.exc import IntegrityError

from foms.areas.ship_assign.queries.change_events import stored_answer
from foms.areas.ship_assign.queries.orders import find_order
from foms.areas.ship_assign.routes.guards import shipment_edit_gate
from foms.areas.ship_assign.service.change_alerts import (
    SHIPMENT_ACK_EVENT,
    collect_shipment_change_alerts,
)
from foms.core.auth import log_access
from foms.core.cache import DASHBOARD_FAMILY_SHIPMENT, invalidate_dashboard_families
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import IDEMPOTENCY_REPLAY_WINDOW, READ_RECEIPT_TTL
from models import Order, OrderEvent, OrderMutationReceipt

logger = logging.getLogger("foms.api.shipment.change_ack")

#: REV-00 receipt 의 idempotency scope 식별자(free-form). AUTH 게이트는 §2.1 ``SHIPMENT_EDIT``
#: 를 그대로 쓰며 이 문자열은 POLICY_REGISTRY 와 무관하다(생산 ack 와 동일 관례).
_RECEIPT_POLICY_ID = "SHIPMENT_CHANGE_ACK"
_ACK_SOURCE = "shipment_dashboard"


def _idempotency_key(body: dict[str, Any]) -> str | None:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 ``None``(중복제거 안 함)."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _ack_response(order_id: int, cleared: int) -> dict[str, Any]:
    """ack 성공 응답 body 를 만든다(in-place DOM 갱신에 필요한 값 포함).

    Args:
        order_id: 대상 주문 id.
        cleared: 이번 ack 로 사라진 미확인 변경 건수(replay 는 0).

    Returns:
        ``{success, remaining, banner_count_hint, data:{...}}``.
    """
    banner_delta = -1 if cleared > 0 else 0
    return {
        "success": True,
        "remaining": 0,  # Order 불변 ack — 직후 이 주문의 미확인 건수는 언제나 0.
        "banner_count_hint": banner_delta,
        "data": {
            "order_id": order_id,
            "cleared": cleared,
            "remaining": 0,
            "banner_count_hint": banner_delta,
        },
    }


def _stored_ack_response(db: Any, actor_user_id: Any, idem_key: str | None) -> dict[str, Any] | None:
    """(actor, SHIPMENT_CHANGE_ACK, key) receipt 에 저장된 응답. 없으면 ``None``.

    존재하면 이 요청은 replay 다 — event/receipt 를 재기록하지 않고 저장 응답을 돌려준다.

    Args:
        db: 활성 DB 세션.
        actor_user_id: 요청 actor(receipt 소유자).
        idem_key: idempotency key(``None`` 이면 dedupe 하지 않는다).

    Returns:
        저장된 response_body dict 또는 ``None``.
    """
    if not idem_key or actor_user_id is None:
        return None
    return stored_answer(db, actor_user_id, _RECEIPT_POLICY_ID, idem_key)


def _record_ack_receipt(
    db: Any, actor_user_id: Any, order_id: int, idem_key: str,
    body: dict[str, Any], response_body: dict[str, Any],
) -> None:
    """Order 불변 ack 의 REV-00 receipt 1건을 기록한다(mutation_version bump 없음).

    ``execute_order_mutation`` 은 version 을 무조건 bump 하므로 Order 를 바꾸지 않는 ack 에는
    쓸 수 없다. 대신 receipt-only 경로로 남겨 same-token 재요청을 replay(event 0)로 수렴시킨다.
    ``(actor, policy, key)`` unique 제약이 same-token 동시 요청을 막는다(두 번째 insert 는
    flush 에서 ``IntegrityError`` → 호출부가 rollback 후 replay).

    Args:
        db: business 트랜잭션 세션(호출부가 commit 소유).
        actor_user_id: 요청 actor.
        order_id: 대상 주문 id(scope_hash 구성).
        idem_key: idempotency key(≤64자, ``None`` 아님).
        body: 요청 payload(request_hash 계산).
        response_body: replay 시 돌려줄 저장 응답.

    Returns:
        None.
    """
    now = now_utc_naive()
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    db.add(
        OrderMutationReceipt(
            read_receipt_id=str(uuid.uuid4()),
            actor_user_id=actor_user_id,
            policy_id=_RECEIPT_POLICY_ID,
            idempotency_key=idem_key,
            scope_hash=hashlib.sha256(
                f"{_RECEIPT_POLICY_ID}:{order_id}".encode("utf-8")
            ).hexdigest(),
            request_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            response_status=200,
            response_body=response_body,
            resulting_versions={},  # Order 불변 — bump 없음.
            read_expires_at=now + READ_RECEIPT_TTL,
            expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
        )
    )
    db.flush()


def _json_error(message: str, status: int):
    """실패 응답(프로젝트 표준 ``{success, data, error, message}``) + status."""
    return jsonify({
        "success": False, "data": None, "error": message, "message": message,
    }), status


def _unacked_count(db: Any, order: Order, user_id: Any) -> int:
    """ack 직전 이 주문의 미확인 변경 건수(배너 증감 계산용, 배치 쿼리 1회)."""
    collected = collect_shipment_change_alerts(db, [order], user_id)
    return len((collected.get(order.id) or {}).get("alerts") or [])


def _invalidate_shipment_dashboard_cache() -> None:
    """ack 커밋 후 출고 대시보드 family 캐시를 무효화한다(실패는 로그만)."""
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT)
    except Exception:
        logger.warning("[SHIPMENT_ACK] dashboard slice cache invalidate failed", exc_info=True)


def _write_ack(
    db: Any, order: Order, user_id: Any, idem_key: str | None, body: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """확인 기록 · 영수증 · 감사 기록을 한 트랜잭션에 쓴다. 커밋은 부르는 쪽이 한다.

    Returns:
        ``(답, 썼는가)``. 이미 처리한 요청이면 앞서 준 답과 False.
    """
    replayed = _stored_ack_response(db, user_id, idem_key)
    if replayed is not None:
        return replayed, False
    order_id = order.id
    response_body = _ack_response(order_id, _unacked_count(db, order, user_id))
    db.add(OrderEvent(
        order_id=order_id, event_type=SHIPMENT_ACK_EVENT,
        payload={"source": _ACK_SOURCE}, created_by_user_id=user_id,
    ))
    if idem_key is not None:
        try:
            _record_ack_receipt(db, user_id, order_id, idem_key, body, response_body)
        except IntegrityError:
            db.rollback()  # 같은 요청이 동시에 와서 다른 쪽이 먼저 적었다.
            return _ack_response(order_id, 0), False
    ack_context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order_id, action="SHIPMENT_CHANGE_ACKNOWLEDGED", **ack_context),
        user_id,
        auto_commit=False,
        action="SHIPMENT_CHANGE_ACKNOWLEDGED", target_type="order", target_id=int(order_id),
        detail={"source": _ACK_SOURCE, **ack_context},
    )
    return response_body, True


def api_shipment_change_ack(order_id: int):
    """출고 시공일 변경 확인(ack) — 개인별, Order 불변.

    시공팀 차단 → ``SHIPMENT_EDIT`` 판정 → ``OrderEvent(SHIPMENT_CHANGE_ACK)`` 1건 기록 →
    출고 대시보드 캐시 무효화 순으로 처리한다. 삭제(취소)된 주문에도 허용한다(행이 남아 있는
    동안 확인 가능해야 한다 — 존재 여부만 본다).

    Args:
        order_id: 대상 주문 id.

    Returns:
        성공 ``{success, remaining, banner_count_hint, data}``; 미인증 401 / 권한 없음 403 /
        주문 부재 404 / 예외 500 JSON.
    """
    user, denied = shipment_edit_gate()
    if denied is not None:
        return denied

    db = get_db()
    user_id = getattr(user, "id", None)
    body = request.get_json(silent=True) or {}
    idem_key = _idempotency_key(body)
    try:
        order = find_order(db, order_id)
        if order is None:
            return _json_error("주문을 찾을 수 없습니다.", 404)
        response_body, written = _write_ack(db, order, user_id, idem_key, body)
        if not written:
            return jsonify(response_body)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("[SHIPMENT_ACK] change-ack 실패: %s", exc)
        return _json_error(str(exc), 500)

    _invalidate_shipment_dashboard_cache()
    return jsonify(response_body)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.api_shipment_change_ack": api_shipment_change_ack,
}
