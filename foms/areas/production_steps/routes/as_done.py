"""as_done.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from flask import g, jsonify, request

from foms.areas.production_base.service.as_production_done import set_as_production_done
from foms.areas.production_base.service.write_access import (
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_write_production,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.schemas.as_done import (
    AS_PRODUCTION_DONE_ACTION,
    AS_PRODUCTION_UNDONE_ACTION,
)
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.orders.revision import RevisionError
from foms.services.orders.schedule_row_kind import is_as_status
from models import Order


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def api_production_as_done(order_id: int):
    """AS 주문 생산 완료 · 완료 취소 — AS 기록에 한 줄을 쌓고 지금 상태를 돌려준다(같은 값이면 쓰지 않는다)."""
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    done = (request.get_json(silent=True) or {}).get("done")
    if not isinstance(done, bool):
        return _fail(400, "BAD_REQUEST", "완료 값이 올바르지 않아요.")
    db = get_db()
    order = (db.query(Order).filter(Order.id == order_id, Order.deleted_at.is_(None))
             .populate_existing().with_for_update().one_or_none())
    if order is None:
        db.rollback()
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
    if not is_as_status(order):
        db.rollback()
        return _fail(409, "NOT_AS", "AS 주문이 아니에요. 화면을 다시 불러와 주세요.")
    try:
        result = set_as_production_done(db, order, user, done)
    except RevisionError as exc:
        db.rollback()
        return _fail(getattr(exc, "status_code", 409), getattr(exc, "error_code", "CONFLICT"), "저장하지 못했어요. 화면을 다시 불러와 주세요.")
    if result["changed"]:
        _audit_production(order, AS_PRODUCTION_DONE_ACTION if done else AS_PRODUCTION_UNDONE_ACTION, getattr(user, "id", None),
                          note="AS 생산 완료" if done else "AS 생산 완료 취소")
    db.commit()
    if result["changed"]:
        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_PRODUCTION,))
    return jsonify({"success": True, "data": result, "error": None})
