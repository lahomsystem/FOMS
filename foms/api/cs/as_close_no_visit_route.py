"""AS 방문 없이 종료 API — ``POST /api/orders/<id>/as/close-no-visit``.

접수 · 진행 중인 AS 현재 건을 방문 없이 '완료'로 닫는다(방문일은 기록으로만 남고 시공비 · 운임 · 날 계산에서 빠진다).
권한은 AS 접수 취소와 같다(관리자 · CS 능력, 회계팀 포함). 서비스는 :mod:`foms.services.orders.as_close_no_visit`.
``as_orders`` 맨 아래에서 불러 와 같은 블루프린트에 붙는다(그 파일이 커서 따로 둠).
"""
from __future__ import annotations

import logging

from flask import jsonify, request, session

from db import get_db
from foms.api.cs.as_orders import (
    _audit_as,
    _idempotency_key,
    _invalidate_shipment_asrec_caches,
    _load_active_order,
    _request_hash,
    _scope_hash,
    erp_orders_as_bp,
    get_user_by_id,
    login_required,
)
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.as_close_no_visit import NO_VISIT_REASON_MAX, close_as_without_visit
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.as_cancel_policy import user_may_cancel_as
from foms.services.orders.as_no_visit_policy import CLOSE_NO_VISIT_FORBIDDEN_MESSAGE
from foms.services.orders.revision import RevisionError

logger = logging.getLogger(__name__)


def _fail(message: str, status: int):
    return jsonify({"success": False, "data": None, "error": message}), status


@erp_orders_as_bp.route("/<int:order_id>/as/close-no-visit", methods=["POST"])
@login_required
@erp_edit_required
def api_as_close_no_visit(order_id: int):
    """접수 · 진행 중인 AS 현재 건을 방문 없이 완료로 닫는다.

    Args:
        order_id: 대상 주문 PK. 본문 ``{reason}``(필수, 앞뒤 공백 뺀 1~500자) · ``cycle_id``(선택).

    Returns:
        ``{success, data: {order_id, cycle_id, status: "AS_COMPLETED"}, error}``. 권한 없음 403,
        사유 없음 · 너무 김 400, 접수 · 진행 중이 아님 409.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return _fail("주문을 찾을 수 없습니다.", 404)
    data = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    if not user_may_cancel_as(get_user_by_id(user_id)):
        return _fail(CLOSE_NO_VISIT_FORBIDDEN_MESSAGE, 403)
    reason = str(data.get("reason") or "").strip()
    if not reason:
        return _fail("종료 사유를 적어 주세요.", 400)
    if len(reason) > NO_VISIT_REASON_MAX:
        return _fail(f"종료 사유는 {NO_VISIT_REASON_MAX}자까지 적을 수 있어요.", 400)
    try:
        close_as_without_visit(
            db, order_id=order_id, actor_user_id=user_id, reason=reason,
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_CLOSE_NO_VISIT", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001 — 계약 위반은 409, 그 외 500 (다른 AS 명령과 같은 갈래)
        db.rollback()
        if isinstance(exc, (ValueError, RevisionError)):
            return _fail(str(exc), 409)
        logger.error("AS close-no-visit failed", exc_info=True)
        return _fail(str(exc), 500)
    cycle = current_cycle(order.structured_data or {}) or {}
    _audit_as(order, "AS_CLOSED_NO_VISIT", user_id, note=reason, extra={"reason": reason})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_close_no_visit")
    return jsonify({
        "success": True,
        "data": {"order_id": order_id, "cycle_id": cycle.get("cycle_id"), "status": "AS_COMPLETED"},
        "error": None,
    })


__all__ = ["api_as_close_no_visit"]
