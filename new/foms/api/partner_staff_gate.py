"""협력사 명세서 계열 우리 CS JSON API 세 곳(명세서 · 입금 장부 · 옵션 채우기)이 같이 쓰는 문지기와 실패 응답.

ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER 만 통과한다(:func:`foms.services.partners.statements.can_manage_statements`).
응답은 ``{"success", "data", "error"}``.
"""
from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify

from foms.services.partners.statements import can_manage_statements

__all__ = ["fail", "staff"]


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
