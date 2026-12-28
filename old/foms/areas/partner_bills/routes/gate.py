"""거래명세서 주소가 함께 쓰는 문과 답."""

from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify

from foms.areas.partner_bills.service.statements import can_manage_statements


def ok(data: Any, status: int = 200):
    """성공 응답 ``(json, status)`` — 브라우저가 남겨 두지 않게 한다."""
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str):
    """실패 응답 ``(json, status)``."""
    return jsonify({"success": False, "data": None, "error": error}), status


def staff() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """로그인한 CS 담당 · 관리자면 ``(user, None)``, 아니면 ``(None, 실패 응답)``."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, fail(401, "로그인이 필요합니다.")
    if not can_manage_statements(user):
        return None, fail(403, "CS 팀과 관리자만 쓸 수 있습니다.")
    return user, None
