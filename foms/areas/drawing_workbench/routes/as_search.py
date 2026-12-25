"""AS 주문 찾기의 주소."""

from __future__ import annotations

from flask import current_app, g, jsonify, request

from foms.areas.drawing_workbench.service import as_search
from foms.core.db import get_db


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
