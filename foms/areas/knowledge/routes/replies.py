"""회사 지식 주소들이 함께 쓰는 답 · 본문 읽기 · 권한 확인."""

from __future__ import annotations

from typing import Any, Callable, Optional

from flask import g, jsonify, request

from foms.areas.knowledge.service.items.access import screen_viewer
from foms.areas.knowledge.service.items.scope import Viewer
from foms.core.db import get_db

__all__ = ["NOT_FOUND", "body", "read", "reply", "viewer_or_denied"]

NOT_FOUND = "찾을 수 없습니다."


def reply(status: int, data: Any, error: Optional[str]) -> tuple[Any, int]:
    """응답 — 사람마다 보이는 것이 달라 캐시하지 않는다."""
    response = jsonify({"success": error is None, "data": data, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def body() -> dict[str, Any]:
    """JSON 본문(객체 아니면 빈 dict)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def viewer_or_denied() -> tuple[Optional[Viewer], Optional[tuple[Any, int]]]:
    """로그인 안 함 401 · 열 수 없는 사람 404 · 열 수 있으면 (Viewer, None)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, reply(401, None, "로그인이 필요합니다.")
    viewer = screen_viewer(user)
    if viewer is None:
        return None, reply(404, None, NOT_FOUND)
    return viewer, None


def read(build: Callable[[Any, Viewer], Any]) -> tuple[Any, int]:
    """권한 확인 → 읽기 → 읽기 트랜잭션 닫기. ``build`` 가 ``None`` 을 돌려주면 404."""
    viewer, denied = viewer_or_denied()
    if denied:
        return denied
    db = get_db()
    try:
        data = build(db, viewer)
    finally:
        db.rollback()  # 읽기만 — 트랜잭션을 닫는다
    return reply(200, data, None) if data is not None else reply(404, None, NOT_FOUND)
