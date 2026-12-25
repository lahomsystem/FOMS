"""수수료 주소가 함께 쓰는 답 꼴과 권한 확인."""

from __future__ import annotations

from typing import Any, Optional

from flask import g, jsonify

from foms.services.settlement_channel_access import is_accounting_or_admin

SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."


def ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str, data: Any = None):
    return jsonify({"success": False, "data": data, "error": error}), status


def signed_in_user() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, fail(401, "로그인이 필요해요.")
    return user, None


def accounting_user() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """회계팀 · 관리자만(정산 화면과 같은 게이트). 협력사 계정은 role 과 무관하게 거부."""
    user, denied = signed_in_user()
    if denied:
        return None, denied
    if not is_accounting_or_admin(user) or getattr(user, "partner_org_id", None) is not None:
        return None, fail(403, "회계팀과 관리자만 볼 수 있어요.")
    return user, None
