"""보내기와 고친 까닭 주소가 함께 쓰는 응답과 권한 확인."""

from __future__ import annotations

from typing import Any, Optional, Protocol

from flask import g, jsonify

from foms.areas.assistant.service.send.auth import can_use_send_screen


class ServiceResult(Protocol):
    """서비스가 돌려주는 결과에서 응답을 만들 때 읽는 칸."""

    ok: bool
    code: str
    message: str
    data: dict[str, Any]
    status: int


def no_store(response: Any) -> Any:
    """캐시하지 않게 한다. 보내기 상태가 바로 바뀌기 때문이다."""
    response.headers["Cache-Control"] = "private, no-store"
    return response


def fail(status: int, error: str) -> tuple[Any, int]:
    """실패 응답. 미리 정해 둔 글만 싣는다."""
    return no_store(jsonify({"success": False, "data": None, "error": error})), status


def reply(result: ServiceResult) -> tuple[Any, int]:
    """서비스 결과를 응답으로 바꾼다."""
    data = {"code": result.code, "message": result.message, **result.data}
    body = {"success": result.ok, "data": data, "error": None if result.ok else result.message}
    return no_store(jsonify(body)), result.status


def staff_user() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """보내기 화면을 쓸 수 있는 사용자면 (사용자, None), 아니면 (None, 401 · 403 응답)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, fail(401, "로그인이 필요합니다.")
    if not can_use_send_screen(user):
        return None, fail(403, "상담 직원 · 관리자만 쓸 수 있습니다.")
    return user, None
