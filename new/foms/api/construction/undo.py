"""시공 탭 처리 취소 API — 마지막에 누른 단추 하나를 되돌린다(설계서 2026-12-22-construction-undo).

``POST /api/orders/<id>/construction/undo`` ``{undo_id}``. 규칙 · 권한 · 막는 까닭은 서비스
(:mod:`foms.services.construction.undo`)가 정한다. 여기서는 감사 · 커밋 · 알림만 한다.
"""
from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from db import get_db
from foms.api.construction.orders import (
    _audit_construction,
    _idempotency_key,
    _request_hash,
    _scope_hash,
    erp_orders_construction_bp,
    get_user_by_id,
    login_required,
)
from foms.api.cs.as_construction_push import push_as_room_after_cancel
from foms.api.cs.as_orders import _audit_as, _invalidate_shipment_asrec_caches
from foms.services.construction.undo import UndoError, undo_last
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.installer_notices import notify_construction_undone
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError
from foms.services.partners.notify import notify_partner_construction_undone
from models import Order

_ERR_CHANGED = "그사이 주문이 바뀌어 취소하지 못했습니다. 화면을 새로 고쳐 주세요."


def _fail(error: str, status: int, code: str = ""):
    return jsonify({"success": False, "data": None, "error": error, "message": error, "code": code}), status


@erp_orders_construction_bp.route("/<int:order_id>/construction/undo", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_construction_undo(order_id: int):
    """맨 뒤에 누른 시공 탭 처리 하나를 되돌린다(누른 본인은 그날, 사무실은 언제든)."""
    db = get_db()
    order = db.get(Order, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return _fail("주문을 찾을 수 없습니다.", 404)
    raw = request.get_json(silent=True)
    body: dict[str, Any] = raw if isinstance(raw, dict) else {}
    undo_id = str(body.get("undo_id") or "").strip()
    if not undo_id:
        return _fail("취소할 처리를 찾지 못했습니다. 화면을 새로 고쳐 주세요.", 400)
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    try:
        done = undo_last(
            db, order_id=order_id, user=user, undo_id=undo_id, today=get_today_kst(),
            scope_hash=_scope_hash("CONSTRUCTION_UNDO", order_id), request_hash=_request_hash(body),
            idempotency_key=_idempotency_key(body))
        if not done["replayed"]:
            _audit_construction(order, "CONSTRUCTION_UNDONE", user_id, note=done["label"],
                                extra={"action": done["action"], "new_stage": done["stage"]})
            if done["cycle_id"]:
                _audit_as(order, "AS_CANCELLED", user_id, note=done["label"], extra={"reason": done["label"]})
        db.commit()
    except UndoError as exc:
        db.rollback()
        return _fail(str(exc), exc.status_code, exc.code)
    except (TransitionError, RevisionError, ValueError):   # ValueError = AS 건 규칙 위반(그사이 바뀜)
        db.rollback()
        log_handled_exception("construction undo conflict")
        return _fail(_ERR_CHANGED, 409, "UNDO_CONFLICT")
    except Exception:  # noqa: BLE001 - 속 글을 화면에 내보내지 않는다
        db.rollback()
        log_handled_exception("construction undo")
        return _fail("취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.", 500)
    if done["replayed"]:
        return jsonify({"success": True, "data": {"replayed": True}, "error": None})
    _after_commit(db, order, user, user_id, done)
    return jsonify({"success": True, "data": {"action": done["action"], "new_status": done["stage"]},
                    "message": f"{done['label']} 처리했습니다.", "error": None})


def _after_commit(db: Any, order: Order, user: Any, user_id: Any, done: dict[str, Any]) -> None:
    """처음 알림을 받은 곳에만 취소를 알린다(사장님 2026-12-22 "취소했다고 알리기")."""
    if done["cycle_id"]:
        _invalidate_shipment_asrec_caches("api_construction_undo")
        push_as_room_after_cancel(order, user, done["cycle_id"])
    if done["done_told"]:
        notify_partner_construction_undone(db, order)
        notify_construction_undone(db, order, getattr(user, "name", None) or "", actor_user_id=user_id)
