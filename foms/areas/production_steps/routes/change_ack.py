"""생산 화면에서 주문이 바뀐 것을 [확인] 하는 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.production_steps.routes.answers import refused_with_message
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_change_ack_required,
)
from foms.areas.production_steps.service.change_ack import acknowledge_change
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from models import Order

__all__ = ["NEW_VIEWS"]


@login_required
@production_change_ack_required
def api_production_change_ack(order_id: int):
    """바뀐 것을 확인했다고 남긴다. 주문은 고치지 않고, 지운 주문도 확인할 수 있다."""
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if order is None:
            return refused_with_message(404, "주문을 찾을 수 없어요.")
        body = request.get_json(silent=True) or {}
        answer = {"success": True, "data": {"order_id": order_id}}
        if acknowledge_change(db, order, session.get("user_id"), body, idempotency_key_of(body), answer):
            db.commit()
        return jsonify(answer)
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        log_handled_exception("바뀐 것 확인")
        db.rollback()
        return refused_with_message(500, "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.")


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_production_change_ack": api_production_change_ack}
