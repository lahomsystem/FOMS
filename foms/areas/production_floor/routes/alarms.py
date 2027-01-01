"""내가 아직 누르지 않은 생산 알람을 내준다."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.part_access import VIEW_ADMIN, part_view_mode
from foms.areas.production_floor.queries.alarms import pending_for
from foms.core.clock import now_utc_naive
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


def api_production_alarms_pending():
    """내(본인) 안 누른 생산 알람 — 화면을 열 때 · 다시 보일 때 · 소켓이 다시 붙을 때 · [확인]으로 줄이 비었을 때만 묻는다."""
    empty = {"urgent": [], "notices": []}
    user = getattr(g, "current_user", None)
    if user is None or not floor_alarm.enabled():
        return _answer(empty)
    if not can_view_production_home(user):
        return jsonify({"success": False, "data": {"code": "FORBIDDEN"}, "error": "생산 화면을 볼 수 있는 직원만 받을 수 있어요."}), 403
    if part_view_mode(user) == VIEW_ADMIN:  # 관리자는 생산 사이렌 · 생산 알람을 받지 않는다. 이미 받아 둔 것도 다시 띄우지 않는다.
        return _answer(empty)
    db = get_db()
    try:
        return _answer(pending_for(db, int(user.id), now_utc_naive()))
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("현장 알람 목록")
        return jsonify({"success": False, "data": {"code": "READ_FAILED"}, "error": "알람을 받아 오지 못했어요. 잠시 뒤 다시 열어 주세요."}), 500


def _answer(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"production_alarms.api_production_alarms_pending": api_production_alarms_pending}
