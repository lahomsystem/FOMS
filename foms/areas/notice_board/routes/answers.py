"""공지 주소들이 함께 쓰는 답 모양과 들어올 수 있는 사람."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import Response, g, jsonify, redirect, request

from foms.areas.notice_board.service.images import image_target

logger = logging.getLogger("foms.api.notices")
_ADMIN_ROLES = frozenset({"ADMIN", "MANAGER"})
_NOT_FOUND = "공지를 찾을 수 없습니다."
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _ok(data: Any, status: int = 200) -> tuple[Any, int]:
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _fail(status: int, error: str) -> tuple[Any, int]:
    return jsonify({"success": False, "data": None, "error": error}), status


def _signed_in() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """켜진 로그인 사용자(본사 · 협력사 모두) — 아니면 401."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, _fail(401, "로그인이 필요합니다.")
    return user, None


def _admin() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """켜진 ADMIN · MANAGER(본사 직원) — 아니면 401 · 403."""
    user, denied = _signed_in()
    if denied:
        return None, denied
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role not in _ADMIN_ROLES or getattr(user, "partner_org_id", None) is not None:
        return None, _fail(403, "관리자만 쓸 수 있습니다.")
    return user, None


def _image_response(key: str):
    """저장소 사진 응답 — 클라우드는 짧은 서명 주소로 302, 로컬(개발)은 바이트. 둘 다 캐시하지 않는다(권한 뒤 주소)."""
    try:
        target = image_target(key)
    except Exception:  # noqa: BLE001 — 저장소 오류는 사진 없음으로 본다
        logger.warning("[NOTICE] 공지 사진 주소 만들기 실패", exc_info=True)
        target = None
    if target is None:
        return _fail(404, "사진을 찾을 수 없습니다.")
    response = redirect(target[1]) if target[0] == "redirect" else Response(target[1], mimetype=target[2])
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _body() -> dict[str, Any]:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}
