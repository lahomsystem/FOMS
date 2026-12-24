"""도면팀 받은 요청 서랍 API(설계서 2026-12-20-drawing-request-drawer §3-3 · §5 · §6).

* ``GET /erp/api/drawing-workbench/request-drawer`` — 서랍이 뜬 뒤 한 번 받아 온다. 쿼리 2개(약속 3개 이하).
  응답 ``{success, data: {today, items: [...]}, error}``(줄 꼴은 :mod:`~foms.services.drawing.request_drawer_rows`).
* ``POST /erp/api/drawing-workbench/request-drawer/dismiss`` — '시공일 지남' 줄 · 도면을 보낸 AS 줄의 [확인]. ``{note_ids: [...]}`` 를 누른 사람 서랍에서만
  뺀다(AS 는 '끝남' 칩으로 옮긴다). 안 끝난 AS 가 섞여 있으면 409.
* 스위치 ``FOMS_DRAWING_REQUEST_DRAWER`` 가 꺼지면 없는 길과 같은 404. 로그인 안 됨 401, 도면팀 · 관리자 아니면 403.
* 템플릿 값 ``drawing_request_drawer_on`` — 서랍 뼈대를 그릴지(조회 없음, 작업실 라우트에 쿼리를 더하지 않는다).
"""

from __future__ import annotations

from flask import Blueprint, abort, g, jsonify, request

from db import get_db
# 감사 = log_access(대신 로그인 표지 · detail 정규화). api → web 새 import 는 레이어 래칫이 막아, 옆 파일처럼 같은 층에서 받는다.
from foms.api.drawing.erp_orders_drawing import log_access
from foms.services.audit_message_display import describe_action
from foms.services.drawing import request_drawer
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.request_write_guard import require_same_origin_write

drawing_request_drawer_bp = Blueprint("drawing_request_drawer", __name__, url_prefix="/erp/api/drawing-workbench")


@drawing_request_drawer_bp.app_context_processor
def _inject_drawer_switch() -> dict[str, bool]:
    return {"drawing_request_drawer_on": request_drawer.applies(getattr(g, "current_user", None))}


def _fail(message: str, status: int):
    return jsonify({"success": False, "data": None, "error": message}), status


def _refusal(user):
    """서랍을 못 쓰는 사람이면 거절 응답, 쓸 수 있으면 None(스위치 꺼짐은 404)."""
    if not request_drawer.enabled():
        abort(404)
    if user is None:
        return _fail("로그인이 필요합니다.", 401)
    if not request_drawer.applies(user):
        return _fail("도면팀만 볼 수 있습니다.", 403)
    return None


@drawing_request_drawer_bp.route("/request-drawer", methods=["GET"])
def api_request_drawer():
    user = getattr(g, "current_user", None)
    refused = _refusal(user)
    if refused:
        return refused
    response = jsonify({"success": True, "data": request_drawer.drawer_data(get_db(), user), "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


@drawing_request_drawer_bp.route("/request-drawer/dismiss", methods=["POST"])
@require_same_origin_write("X-FOMS-Notification-Write")
def api_request_drawer_dismiss():
    user = getattr(g, "current_user", None)
    refused = _refusal(user)
    if refused:
        return refused
    body = request.get_json(silent=True)
    ids = body.get("note_ids") if isinstance(body, dict) else None
    if not isinstance(ids, list) or not 0 < len(ids) <= request_drawer.MAX_NOTES or any(type(i) is not int for i in ids):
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
