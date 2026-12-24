"""도면팀 받은 요청 서랍 API(설계서 2026-12-20-drawing-request-drawer §3-3 · §5 · §6).

* ``GET /erp/api/drawing-workbench/request-drawer`` — 서랍이 뜬 뒤 한 번 받아 온다. 쿼리 2개(약속 3개 이하).
  응답 ``{success, data: {today, items: [...]}, error}``(줄 꼴은 :mod:`~foms.services.drawing.request_drawer_rows`).
* 스위치 ``FOMS_DRAWING_REQUEST_DRAWER`` 가 꺼지면 없는 길과 같은 404. 로그인 안 됨 401, 도면팀 · 관리자 아니면 403.
* 템플릿 값 ``drawing_request_drawer_on`` — 서랍 뼈대를 그릴지(조회 없음, 작업실 라우트에 쿼리를 더하지 않는다).
"""

from __future__ import annotations

from flask import Blueprint, abort, g, jsonify

from db import get_db
from foms.services.drawing import request_drawer

drawing_request_drawer_bp = Blueprint("drawing_request_drawer", __name__, url_prefix="/erp/api/drawing-workbench")


@drawing_request_drawer_bp.app_context_processor
def _inject_drawer_switch() -> dict[str, bool]:
    return {"drawing_request_drawer_on": request_drawer.applies(getattr(g, "current_user", None))}


@drawing_request_drawer_bp.route("/request-drawer", methods=["GET"])
def api_request_drawer():
    if not request_drawer.enabled():
        abort(404)
    user = getattr(g, "current_user", None)
    if user is None:
        return jsonify({"success": False, "data": None, "error": "로그인이 필요합니다."}), 401
    if not request_drawer.applies(user):
        return jsonify({"success": False, "data": None, "error": "도면팀만 볼 수 있습니다."}), 403
    response = jsonify({"success": True, "data": request_drawer.drawer_data(get_db(), user), "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
