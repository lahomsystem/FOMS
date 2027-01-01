"""불량 한 줄을 처리했다고 적거나 취소하는 주소."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import defect_write
from foms.areas.production_base.service.defect_board import board_on, can_resolve
from foms.areas.production_base.service.defect_board_read import resolved_view
from foms.areas.production_base.service.write_access import (
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_write_production,
)
from foms.areas.production_steps.queries.locked_rows import lock_defect
from foms.areas.production_steps.queries.orders import audit_production
from foms.areas.production_steps.routes.answers import refused_with_code
from foms.areas.production_steps.schemas.defects import (
    BAD_REQUEST_MESSAGE,
    DISABLED_MESSAGE,
    NOT_FOUND_MESSAGE,
    RESOLVE_FORBIDDEN_MESSAGE,
    SAVE_FAILED_MESSAGE,
)
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from models import ProductionDefect

__all__ = ["NEW_VIEWS"]


def _defect_body(row: ProductionDefect) -> dict[str, Any]:
    """답에 실을 불량 줄. ``at`` 은 시간대를 적지 않은 UTC 이고 ``at_label`` 은 화면에 보일 한국 시각이다."""
    shown = resolved_view(row)
    return {"id": int(row.id), "resolved": shown is not None, "by": shown["by"] if shown else None,
            "at": row.resolved_at.isoformat() if shown else None, "at_label": shown["at_label"] if shown else None}


def api_production_defect_resolve(order_id: int, defect_id: int):
    """``{done}`` 을 받아 불량 한 줄을 처리한 것으로 적거나 처리를 취소한다. 반장과 관리자만 쓴다."""
    if not board_on():
        return refused_with_code(404, "DISABLED", DISABLED_MESSAGE)
    user = getattr(g, "current_user", None)
    if user is None:
        return refused_with_code(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_write_production(user):
        return refused_with_code(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    if not can_resolve(user):
        return refused_with_code(403, "RESOLVE_FORBIDDEN", RESOLVE_FORBIDDEN_MESSAGE)
    body = request.get_json(silent=True)
    done = body.get("done") if isinstance(body, dict) else None
    if not isinstance(done, bool):
        return refused_with_code(400, "BAD_REQUEST", BAD_REQUEST_MESSAGE)
    db = get_db()
    try:
        found = lock_defect(db, order_id, defect_id)
        if found is None:
            db.rollback()
            return refused_with_code(404, "DEFECT_NOT_FOUND", NOT_FOUND_MESSAGE)
        row, order = found
        if defect_write.resolve(db, row, user, done):
            kind = defect_write.RESOLVED_EVENT if done else defect_write.UNRESOLVED_EVENT
            audit_production(order, kind, user.id, note=row.reason, extra={"defect_id": int(row.id), "reason": row.reason})
        data = {"defect": _defect_body(row)}
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("불량 처리")
        return refused_with_code(500, "SAVE_FAILED", SAVE_FAILED_MESSAGE)
    return jsonify({"success": True, "data": data, "error": None})


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production_defects.api_production_defect_resolve": api_production_defect_resolve}
