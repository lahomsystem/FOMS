"""생산 보류를 걸고 푸는 주소."""

from __future__ import annotations

import logging

from flask import request, session

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.order_write_helpers import (
    transition_error_response,
)
from foms.areas.production_base.service.part_access import (
    HOLD_LEAD_ONLY_MESSAGE,
    RELEASE_LEAD_ONLY_MESSAGE,
)
from foms.areas.production_steps.queries.orders import find_live_order
from foms.areas.production_steps.routes.answers import ok, order_not_found, refused
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.production_steps.service.hold import change_hold, record_hold
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.order_transition_service import TransitionError
from foms.core.order_doc import RevisionError

logger = logging.getLogger(__name__)

__all__ = ["NEW_VIEWS"]


@login_required
@production_steps_edit_required
@lead_or_admin_required(lambda body: HOLD_LEAD_ONLY_MESSAGE if body.get("active") else RELEASE_LEAD_ONLY_MESSAGE)
def api_production_hold(order_id: int):
    """``{active, reason?, idempotency_key?}`` 를 받아 보류를 걸거나 푼다. 이미 그 상태면 409 다."""
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        active = payload.get("active")
        if not isinstance(active, bool):
            return refused(400, "active 값(bool)이 올바르지 않아요.")
        reason_raw = payload.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""

        order = find_live_order(db, order_id)
        if order is None:
            return order_not_found()
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        try:
            result = change_hold(db, order_id, user_id, active, reason, payload, idempotency_key_of(payload))
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return transition_error_response(exc)
        hold = record_hold(db, order, user, user_id, active, reason, result.replayed)
        db.commit()
        floor_alarm.flush(db)  # 커밋한 뒤에 보내야 되감긴 일이 알람으로 나가지 않는다
        return ok({"hold": hold})
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        db.rollback()
        logger.warning("보류를 저장하다 오류가 났다", exc_info=True)
        return refused(500, str(exc))


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_production_hold": api_production_hold}
