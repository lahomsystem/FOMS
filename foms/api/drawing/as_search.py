"""도면 작업실 보드 검색 — 판 밖 주문(지난 기록 · 모든 단계) 찾기 API(읽기 전용).

* ``GET /erp/api/drawing-workbench/as-search?q=...`` — 응답 ``{success, data: {items: [...]}, error}``
  (줄 꼴은 :mod:`~foms.services.drawing.as_search`). 검색어 2자 미만이면 빈 목록.
* 문: 도면 작업실 화면(``/erp/drawing-workbench``)과 같다 — 로그인한 사용 중 계정. 로그인 안 됨 401.
"""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from db import get_db
from foms.services.drawing import as_search

drawing_as_search_bp = Blueprint("drawing_as_search", __name__, url_prefix="/erp/api/drawing-workbench")


@drawing_as_search_bp.route("/as-search", methods=["GET"])
def api_as_search():
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None or getattr(user, "is_active", None) is False:
        return jsonify({"success": False, "data": None, "error": "로그인이 필요합니다."}), 401
    try:
        items = as_search.search_ended_orders(get_db(), request.args.get("q"), user)
    except Exception:  # noqa: BLE001 — 읽기 전용 보조 검색이라 화면을 막지 않고 실패를 알린다
        current_app.logger.exception("drawing as-search failed")
        return jsonify({"success": False, "data": None, "error": "지난 기록을 찾지 못했어요. 잠시 뒤 다시 해 주세요."}), 500
    response = jsonify({"success": True, "data": {"items": items}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200
