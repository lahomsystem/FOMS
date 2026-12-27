"""출고 상태를 바꾸는 주소."""

from __future__ import annotations

import logging

from flask import jsonify, request, session

from foms.areas.production_base.service.order_write_helpers import (
    transition_error_response,
)
from foms.areas.production_steps.queries.orders import (
    audit_production,
    find_live_order,
)
from foms.areas.production_steps.routes.answers import ok, order_not_found, refused
from foms.areas.production_steps.routes.orders_gates import idempotency_key_of
from foms.areas.production_steps.service.logistics import change_logistics
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.order_transition_service import TransitionError
from foms.core.order_doc import RevisionError

logger = logging.getLogger(__name__)

__all__ = ["NEW_VIEWS"]


@login_required
def api_set_logistics_status(order_id: int):
    """``{status, idempotency_key?}`` 를 받아 출고 상태를 바꾼다. 출고를 고칠 수 있는 사람만 쓴다."""
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        target = payload.get("status")
        if not isinstance(target, str) or not target.strip():
            return refused(400, "status 값이 올바르지 않아요.")
        target = target.strip()

        user_id = session.get("user_id")
        decision = evaluate_policy(POLICY_REGISTRY["SHIPMENT_EDIT"], get_user_by_id(user_id))
        if not decision.allowed:
            return jsonify({"success": False, "code": decision.code, "message": decision.reason}), decision.status
        order = find_live_order(db, order_id)
        if order is None:
            return order_not_found()
        try:
            change_logistics(db, order, target, user_id, payload, idempotency_key_of(payload))
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return transition_error_response(exc)
        audit_production(order, "LOGISTICS_STATUS_CHANGED", user_id, note=target,
                          extra={"logistics_status": target})
        db.commit()
        return ok({"logistics_status": target})
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        db.rollback()
        logger.warning("출고 상태를 저장하다 오류가 났다", exc_info=True)
        return refused(500, str(exc))


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_set_logistics_status": api_set_logistics_status}
