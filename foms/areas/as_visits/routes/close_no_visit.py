"""방문 없이 끝내는 주소."""

from __future__ import annotations

import logging

from flask import jsonify, request, session

from foms.areas.as_visits.routes.answers import _idempotency_key, _load_active_order
from foms.areas.as_visits.service.cancel_policy import user_may_cancel_as
from foms.areas.as_visits.service.close_no_visit import NO_VISIT_REASON_MAX, close_as_without_visit
from foms.areas.as_visits.service.no_visit_policy import CLOSE_NO_VISIT_FORBIDDEN_MESSAGE
from foms.areas.as_visits.service.receipts import _request_hash, _scope_hash
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.areas.as_visits.service.status import current_cycle
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.revision import RevisionError

logger = logging.getLogger("foms.api.cs.as_close_no_visit_route")


def _fail(message: str, status: int):
    return jsonify({"success": False, "data": None, "error": message}), status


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
