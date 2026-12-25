"""시공 처리 취소의 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.api.cs.as_orders import _audit_as, _invalidate_shipment_asrec_caches
from foms.areas.construction_work.routes.common import Answer, read_idempotency_key, read_order
from foms.areas.construction_work.service.as_room_push import push_as_room_after_cancel
from foms.areas.construction_work.service.requests import (
    audit_construction,
    is_gone,
    request_hash,
    scope_hash,
)
from foms.areas.construction_work.service.undo import UndoError, undo_last
from foms.core.auth import get_user_by_id, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.installer_notices import notify_construction_undone
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError
from foms.services.partners.notify import notify_partner_construction_undone
from models import Order

_ERR_CHANGED = "그사이 주문이 바뀌어 취소하지 못했습니다. 화면을 새로 고쳐 주세요."


def _fail(error: str, status: int, code: str = "") -> Answer:
    """취소하지 못한 까닭을 답으로 만든다."""
    return jsonify({"success": False, "data": None, "error": error, "message": error, "code": code}), status


@login_required
@erp_construction_edit_required
def api_construction_undo(order_id: int) -> Answer:
    """시공 화면에서 맨 뒤에 누른 처리 하나를 되돌린다. 누른 본인은 그날만, 사무실은 언제든 할 수 있다."""
    db = get_db()
    order = read_order(db, order_id)
    if order is None or is_gone(order):
        return _fail("주문을 찾을 수 없습니다.", 404)
    raw = request.get_json(silent=True)
    body: dict[str, Any] = raw if isinstance(raw, dict) else {}
    undo_id = str(body.get("undo_id") or "").strip()
    if not undo_id:
        return _fail("취소할 처리를 찾지 못했습니다. 화면을 새로 고쳐 주세요.", 400)
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    try:
        done = _undo(db, order, user, user_id, undo_id, body)
        db.commit()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 저장을 되돌리고, 속 글은 화면에 내보내지 않는다
        db.rollback()
        return _refusal(exc)
    if done["replayed"]:
        return jsonify({"success": True, "data": {"replayed": True}, "error": None})
    _after_commit(db, order, user, user_id, done)
    return jsonify({"success": True, "data": {"action": done["action"], "new_status": done["stage"]},
                    "message": f"{done['label']} 처리했습니다.", "error": None})


def _undo(db: Any, order: Order, user: Any, user_id: Any, undo_id: str, body: dict[str, Any]) -> dict[str, Any]:
    """처리를 되돌리고 감사 기록을 남긴다. 같은 요청이 다시 온 것이면 감사 기록을 또 남기지 않는다."""
    done = undo_last(
        db, order_id=order.id, user=user, undo_id=undo_id, today=get_today_kst(),
        scope_hash=scope_hash("CONSTRUCTION_UNDO", order.id), request_hash=request_hash(body),
        idempotency_key=read_idempotency_key(body))
    if not done["replayed"]:
        audit_construction(order, "CONSTRUCTION_UNDONE", user_id, note=done["label"],
                           extra={"action": done["action"], "new_stage": done["stage"]})
        if done["cycle_id"]:
            _audit_as(order, "AS_CANCELLED", user_id, note=done["label"], extra={"reason": done["label"]})
    return done


def _refusal(exc: Exception) -> Answer:
    """오류에 맞는 답. 취소할 수 없는 까닭은 그대로 보여 주고, 나머지는 기록에 남긴다."""
    if isinstance(exc, UndoError):
        return _fail(str(exc), exc.status_code, exc.code)
    # AS 건이 그사이 바뀌면 ValueError 가 난다.
    if isinstance(exc, (TransitionError, RevisionError, ValueError)):
        log_handled_exception("construction undo conflict")
        return _fail(_ERR_CHANGED, 409, "UNDO_CONFLICT")
    log_handled_exception("construction undo")
    return _fail("취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.", 500)


def _after_commit(db: Any, order: Order, user: Any, user_id: Any, done: dict[str, Any]) -> None:
    """처음 누를 때 알림을 받은 곳에만 취소했다고 알린다."""
    if done["cycle_id"]:
        _invalidate_shipment_asrec_caches("api_construction_undo")
        push_as_room_after_cancel(order, user, done["cycle_id"])
    if done["done_told"]:
        notify_partner_construction_undone(db, order)
        notify_construction_undone(db, order, getattr(user, "name", None) or "", actor_user_id=user_id)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_undo": api_construction_undo,
}
