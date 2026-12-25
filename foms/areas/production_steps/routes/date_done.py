"""date_done.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from flask import g, jsonify, request

from foms.areas.production_base.service.date_complete import finish_date
from foms.areas.production_base.service.write_access import (
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_write_production,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from models import Order


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _parse(body: dict[str, Any]) -> tuple[str, bool]:
    """몸 → (날, 완료 여부). 틀리면 ValueError."""
    day = str(body.get("date") or "").strip()
    done = body.get("done")
    try:
        datetime.date.fromisoformat(day)
    except ValueError:
        raise ValueError("날짜 값이 올바르지 않아요.") from None
    if len(day) != 10 or not isinstance(done, bool):
        raise ValueError("날짜 값이 올바르지 않아요.")
    return day, done


def api_production_date_done(order_id: int):
    """그 날 제품 제작 완료 · 완료 취소 — 남은 날이 그 날뿐이면 그 요청 안에서 시공 대기로 넘어간다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    body = request.get_json(silent=True) or {}
    try:
        day, done = _parse(body)
    except ValueError as exc:
        return _fail(400, "BAD_REQUEST", str(exc))
    idem = (str(body.get("idempotency_key") or "").strip() or (request.headers.get("Idempotency-Key") or "").strip())[:64]
    db = get_db()

    def _audit(order: Order, action: str, user_id: Any, note: Any = None, extra: Any = None) -> None:
        _audit_production(order, action, user_id, note=note, extra=extra)

    response = finish_date(db, order_id, user, body, idem or None, day=day, done=done, audit=_audit)
    payload, status = (response if isinstance(response, tuple) else (response, 200))
    if status == 200:
        order = db.get(Order, order_id)
        if order is not None:
            invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_PRODUCTION,))
    return payload, status
