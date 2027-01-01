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

#: 같은 요청인지 가릴 때 쓰는 이름. 권한을 묻는 이름이 아니다. 권한은 ``SHIPMENT_EDIT`` 로 본다.
_RECEIPT_POLICY_ID = "SHIPMENT_CHANGE_ACK"
_ACK_SOURCE = "shipment_dashboard"


def _idempotency_key(body: dict[str, Any]) -> str | None:
    """같은 요청을 가리는 열쇠. 머리글을 먼저 보고 없으면 본문에서 읽는다. 64자가 넘거나 없으면 None 이고, 그러면 겹침을 가리지 않는다."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _ack_response(order_id: int, cleared: int) -> dict[str, Any]:
    """확인 답을 만든다. 화면이 새로 읽지 않고 숫자를 고칠 수 있게 남은 수를 함께 준다.

    Args:
        order_id: 주문 번호.
        cleared: 이번 확인으로 사라진 변경 수. 다시 받은 요청이면 0 이다.
    """
    banner_delta = -1 if cleared > 0 else 0
    return {
        "success": True,
        "remaining": 0,  # 방금 다 확인했으니 이 주문에 남은 것은 늘 0 이다.
        "banner_count_hint": banner_delta,
        "data": {
            "order_id": order_id,
            "cleared": cleared,
            "remaining": 0,
            "banner_count_hint": banner_delta,
        },
    }


def _stored_ack_response(db: Any, actor_user_id: Any, idem_key: str | None) -> dict[str, Any] | None:
    """같은 사람이 같은 열쇠로 이미 받은 답. 있으면 다시 적지 않고 이 답을 돌려준다. 없으면 None 이다."""
    if not idem_key or actor_user_id is None:
        return None
    return stored_answer(db, actor_user_id, _RECEIPT_POLICY_ID, idem_key)


def _record_ack_receipt(
    db: Any, actor_user_id: Any, order_id: int, idem_key: str,
    body: dict[str, Any], response_body: dict[str, Any],
) -> None:
    """이 요청에 준 답을 영수증으로 남긴다. 같은 요청이 다시 오면 이 답을 돌려준다.

    주문을 고치는 공용 함수는 판 번호를 늘 올린다. 확인은 주문을 바꾸지 않으므로 그 함수를 쓰지
    않고 영수증만 적는다. 같은 요청 둘이 동시에 오면 나중 것이 ``IntegrityError`` 로 막히고, 부르는
    쪽이 되감은 뒤 앞선 답을 준다. 커밋은 부르는 쪽이 한다.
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
            resulting_versions={},  # 주문을 바꾸지 않으니 판 번호도 그대로다.
            read_expires_at=now + READ_RECEIPT_TTL,
            expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
        )
    )
    db.flush()


def _json_error(message: str, status: int):
    """실패 답 ``{success, data, error, message}`` 와 상태 번호."""
    return jsonify({
        "success": False, "data": None, "error": message, "message": message,
    }), status


def _unacked_count(db: Any, order: Order, user_id: Any) -> int:
    """이 주문에서 아직 확인하지 않은 변경 수. 배너 숫자를 줄일 때 쓴다."""
    collected = collect_shipment_change_alerts(db, [order], user_id)
    return len((collected.get(order.id) or {}).get("alerts") or [])


def _invalidate_shipment_dashboard_cache() -> None:
    """확인을 저장한 뒤 출고 화면 캐시를 비운다. 실패하면 로그만 남긴다."""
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
    """시공일 변경을 확인했다고 적는다. 사람마다 따로 적고 주문은 바꾸지 않는다.

    시공팀은 확인할 수 없다. 지운 주문도 확인할 수 있다.

    Returns:
        ``{success, remaining, banner_count_hint, data}``. 로그인 안 함 401 · 권한 없음 403 · 주문 없음 404 ·
        그 밖 500.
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
        return _json_error("확인 표시를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)

    _invalidate_shipment_dashboard_cache()
    return jsonify(response_body)


#: 옛 주소 이름마다 부를 새 함수.
NEW_VIEWS = {
    "erp_shipment.api_shipment_change_ack": api_shipment_change_ack,
}
