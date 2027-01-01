"""주문의 공정 칸을 켜고 끄는 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.areas.production_base.service.part_access import steps_lock
from foms.areas.production_base.service.part_mark_gates import GateRefusal
from foms.areas.production_base.service.steps import (
    PRODUCTION_STEP_KEYS,
    VIEW_ONLY_STEP_KEYS,
    normalize_production_steps,
)
from foms.areas.production_steps.queries.orders import find_live_order
from foms.areas.production_steps.routes.answers import (
    Answer,
    ok,
    order_not_found,
    refused,
)
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.service.steps import toggle_step
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.error_logging import log_handled_exception


@login_required
@production_steps_edit_required
def api_production_steps(order_id: int):
    """공정 칸 하나를 바꾼다. 본문은 공정 ``key`` 와 켤지 끌지 ``done``."""
    db = get_db()
    try:
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        lock = steps_lock(user)
        if lock is not None:
            return _forbidden(lock.code, lock.message)
        payload = request.get_json(silent=True) or {}
        refusal = _wrong_step(payload.get("key"), payload.get("done"))
        if refusal is not None:
            return refusal
        order = find_live_order(db, order_id)
        if order is None:
            return order_not_found()
        shown = toggle_step(db, order, user, user_id, payload, idempotency_key_of(payload))
        db.commit()
        return ok(_shown_steps(shown))
    except RevisionError as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
    except GateRefusal as blocked:
        db.rollback()
        return jsonify(blocked.gate.body()), blocked.gate.status
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        log_handled_exception("공정 표시")
        db.rollback()
        return refused(500, "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.")


def _forbidden(code: str, message: str) -> Answer:
    return jsonify({"success": False, "data": {"code": code}, "error": message}), 403


def _wrong_step(key: Any, done: Any) -> Answer | None:
    """바꿀 수 없는 칸이면 거절하는 답, 아니면 None."""
    if key not in PRODUCTION_STEP_KEYS or not isinstance(done, bool):
        return refused(400, "key 또는 done 값이 올바르지 않아요.")
    if key in VIEW_ONLY_STEP_KEYS:
        return _forbidden("STEP_VIEW_ONLY", "엣지는 보기만 하는 공정이에요. 누르지 않아도 다음 공정으로 넘어가요.")
    return None


def _shown_steps(shown: dict[str, Any]) -> dict[str, Any]:
    """화면이 공정 칸과 [제작 완료] 단추를 다시 그릴 값."""
    steps = normalize_production_steps(shown["steps"])
    return {"steps": steps, "done_count": sum(1 for step in steps if step.get("done")), "total": len(steps),
            "complete_ready": shown["complete_ready"], **shown["extras"]}


NEW_VIEWS = {"erp_orders_production.api_production_steps": api_production_steps}
