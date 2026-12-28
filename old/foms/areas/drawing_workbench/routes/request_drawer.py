"""요청 서랍의 주소."""

from __future__ import annotations

from typing import Any

from flask import Response, abort, g, jsonify, request

from foms.areas.drawing_workbench.queries.request_drawer import MAX_NOTES
from foms.areas.drawing_workbench.service import request_drawer
from foms.core.auth import log_access
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.request_write_guard import require_same_origin_write


def _fail(message: str, status: int) -> tuple[Response, int]:
    return jsonify({"success": False, "data": None, "error": message}), status


def _refusal(user: Any) -> tuple[Response, int] | None:
    """서랍을 못 쓰는 사람이면 거절 응답, 쓸 수 있으면 None(스위치 꺼짐은 404)."""
    if not request_drawer.enabled():
        abort(404)
    if user is None:
        return _fail("로그인이 필요합니다.", 401)
    if not request_drawer.applies(user):
        return _fail("도면팀만 볼 수 있습니다.", 403)
    return None


def api_request_drawer():
    user = getattr(g, "current_user", None)
    refused = _refusal(user)
    if refused:
        return refused
    response = jsonify({"success": True, "data": request_drawer.drawer_data(get_db(), user), "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


@require_same_origin_write("X-FOMS-Notification-Write")
def api_request_drawer_dismiss():
    user = getattr(g, "current_user", None)
    refused = _refusal(user)
    if refused:
        return refused
    body = request.get_json(silent=True)
    ids = body.get("note_ids") if isinstance(body, dict) else None
    if not isinstance(ids, list) or not 0 < len(ids) <= MAX_NOTES or any(type(i) is not int for i in ids):
        return _fail("확인할 알림이 없습니다.", 400)
    db = get_db()
    try:
        count = request_drawer.dismiss(db, user, set(ids))
        if not count:
            return _fail("알림을 찾을 수 없습니다.", 404)
        log_access(describe_action("NOTIFICATION_ARCHIVED", target_label="도면 요청 알림", note=f"{count}건 확인"), user.id,
                   auto_commit=False, action="NOTIFICATION_ARCHIVED", target_type="notification", target_id=min(ids),
                   detail={"bulk": count > 1, "count": count, "via": "request_drawer"})
        db.commit()
    except request_drawer.UnfinishedASRequest as exc:
        db.rollback()
        return _fail(str(exc), 409)
    except Exception:
        db.rollback()
        raise
    invalidate_badge_cache_for_user_ids([user.id])
    return jsonify({"success": True, "data": {"count": count}, "error": None})
