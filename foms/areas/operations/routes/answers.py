"""값만 주는 주소들이 함께 쓰는 거절."""

from __future__ import annotations

from flask import Response, jsonify

from foms.core.auth import current_user, is_platform_operator


def refused(message: str, status: int) -> tuple[Response, int]:
    """까닭과 함께 거절한다. 점검 프로그램이 읽는 모양이라 바탕의 거절과 달리 ``data`` 칸이 없다."""
    return jsonify({"success": False, "error": message}), status


def refuse_unless_operator() -> tuple[Response, int] | None:
    """로그인하지 않았으면 401, 프로그램을 돌보는 사람이 아니면 403 을 준다. 그 사람이면 None.

    날마다 도는 점검 프로그램이 부르는 주소라 로그인 화면으로 보내지 않는다.
    """
    user = current_user()
    if user is None:
        return refused("unauthorized", 401)
    if not is_platform_operator(user):
        return refused("forbidden", 403)
    return None
