"""defects.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import defect_write
from foms.areas.production_base.service.defect_board import board_on, can_resolve
from foms.areas.production_base.service.defect_board_read import (
    resolved_view,
    visible_orders,
)
from foms.areas.production_base.service.write_access import (
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_write_production,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.schemas.defects import (
    BAD_REQUEST_MESSAGE,
    DISABLED_MESSAGE,
    NOT_FOUND_MESSAGE,
    RESOLVE_FORBIDDEN_MESSAGE,
    SAVE_FAILED_MESSAGE,
)
from foms.core.db import get_db
from models import Order, ProductionDefect


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _defect_body(row: ProductionDefect) -> dict[str, Any]:
    """응답 줄 값 — ``at`` 은 UTC naive ISO, ``at_label`` 은 화면 글("12/1 16:20", 한국 시각 — 탭 줄과 같은 함수)."""
    shown = resolved_view(row)
    return {"id": int(row.id), "resolved": shown is not None, "by": shown["by"] if shown else None,
            "at": row.resolved_at.isoformat() if shown else None, "at_label": shown["at_label"] if shown else None}


def _locked_line(db: Any, order_id: int, defect_id: int) -> Any:
    """그 주문의 그 줄과 주문 — 불량 줄만 ``FOR UPDATE``(주문 줄은 잠그지 않는다). 탭에 안 보이는 줄 · 없는 줄은 None.

    두 사람이 동시에 누르면 나중 사람이 여기서 기다렸다가 먼저 사람이 커밋한 값을 읽는다(PG READ COMMITTED — 이미 처리됨 = 사건 0).
    """
    return (db.query(ProductionDefect, Order).join(Order, Order.id == ProductionDefect.order_id)
            .filter(ProductionDefect.id == defect_id, ProductionDefect.order_id == order_id, visible_orders())
            .with_for_update(of=ProductionDefect).one_or_none())


def api_production_defect_resolve(order_id: int, defect_id: int):
    """[처리했어요](``done: true``) · [처리 취소](``done: false``) — 그 불량 줄의 처리 표시만 쓰거나 비운다."""
    if not board_on():
        return _fail(404, "DISABLED", DISABLED_MESSAGE)
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    if not can_resolve(user):
        return _fail(403, "RESOLVE_FORBIDDEN", RESOLVE_FORBIDDEN_MESSAGE)
    body = request.get_json(silent=True)
    done = body.get("done") if isinstance(body, dict) else None
    if not isinstance(done, bool):
        return _fail(400, "BAD_REQUEST", BAD_REQUEST_MESSAGE)
    db = get_db()
    try:
        found = _locked_line(db, order_id, defect_id)
        if found is None:
            db.rollback()
            return _fail(404, "DEFECT_NOT_FOUND", NOT_FOUND_MESSAGE)
        row, order = found
        if defect_write.resolve(db, row, user, done):
            kind = defect_write.RESOLVED_EVENT if done else defect_write.UNRESOLVED_EVENT
            _audit_production(order, kind, user.id, note=row.reason, extra={"defect_id": int(row.id), "reason": row.reason})
        data = {"defect": _defect_body(row)}
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "SAVE_FAILED", SAVE_FAILED_MESSAGE)
    return jsonify({"success": True, "data": data, "error": None})
