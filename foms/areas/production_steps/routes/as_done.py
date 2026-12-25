"""AS 주문의 생산 완료를 켜고 끄는 주소."""

from __future__ import annotations

from flask import g, jsonify, request

from foms.areas.production_base.service.as_production_done import set_as_production_done
from foms.areas.production_steps.queries.locked_rows import lock_undeleted_order
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.answers import refused_with_code
from foms.areas.production_steps.routes.done_request import (
    forget_production_screens,
    production_writer_required,
)
from foms.areas.production_steps.schemas.as_done import (
    AS_PRODUCTION_DONE_ACTION,
    AS_PRODUCTION_UNDONE_ACTION,
)
from foms.core.db import get_db
from foms.services.orders.revision import RevisionError
from foms.services.orders.schedule_row_kind import is_as_status

__all__ = ["NEW_VIEWS"]


@production_writer_required
def api_production_as_done(order_id: int):
    """``{done}`` 을 받아 AS 생산 완료를 켜거나 끄고 지금 상태를 답한다. 이미 그 상태면 아무것도 남기지 않는다."""
    done = (request.get_json(silent=True) or {}).get("done")
    if not isinstance(done, bool):
        return refused_with_code(400, "BAD_REQUEST", "완료 값이 올바르지 않아요.")
    db = get_db()
    order = lock_undeleted_order(db, order_id)
    if order is None:
        db.rollback()
        return refused_with_code(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
    if not is_as_status(order):
        db.rollback()
        return refused_with_code(409, "NOT_AS", "AS 주문이 아니에요. 화면을 다시 불러와 주세요.")
    user = g.current_user
    try:
        result = set_as_production_done(db, order, user, done)
    except RevisionError as exc:
        db.rollback()
        return refused_with_code(exc.status_code, exc.error_code, "저장하지 못했어요. 화면을 다시 불러와 주세요.")
    if result["changed"]:
        _audit_production(order, AS_PRODUCTION_DONE_ACTION if done else AS_PRODUCTION_UNDONE_ACTION, user.id,
                          note="AS 생산 완료" if done else "AS 생산 완료 취소")
    db.commit()
    if result["changed"]:
        forget_production_screens(order)
    return jsonify({"success": True, "data": result, "error": None})


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_as_done.api_production_as_done": api_production_as_done}
