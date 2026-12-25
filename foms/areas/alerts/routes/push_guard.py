"""휴대폰 알림이 켜져 있는지, 요청이 우리 화면에서 왔는지 본다."""

from __future__ import annotations

import os
from functools import wraps
from typing import Any, Callable, Optional

from flask import jsonify, session

from foms.services.request_write_guard import require_same_origin_write

WEB_PUSH_FLAG_ENV = "FOMS_WEB_PUSH_ENABLED"
VAPID_PUBLIC_KEY_ENV = "VAPID_PUBLIC_KEY"

# 알림 write 공용 same-origin guard 헤더(notifications 도메인과 동일 값 재사용).
PUSH_WRITE_HEADER = "X-FOMS-Notification-Write"
_TRUTHY = frozenset({"1", "true", "yes", "on"})
push_write_guard = require_same_origin_write(PUSH_WRITE_HEADER)


def _web_push_enabled() -> bool:
    """``FOMS_WEB_PUSH_ENABLED`` env 가 truthy 인지 반환(기본 off)."""
    return (os.environ.get(WEB_PUSH_FLAG_ENV, "") or "").strip().lower() in _TRUTHY


def _vapid_public_key() -> str:
    """설정된 VAPID 공개키 문자열(미설정 시 빈 문자열)."""
    return (os.environ.get(VAPID_PUBLIC_KEY_ENV, "") or "").strip()


def _current_user_id() -> Optional[int]:
    """현재 세션 사용자 id(없으면 None)."""
    return session.get("user_id")


def _is_admin(user: Any) -> bool:
    """current_user 가 ADMIN 인지 판정."""
    return str(getattr(user, "role", "") or "").upper() == "ADMIN"


def require_web_push_enabled(f: Callable[..., Any]) -> Callable[..., Any]:
    """feature flag off 면 404 를 반환하는 게이트 데코레이터(최외곽 적용).

    :param f: 감쌀 뷰 함수
    :return: flag on 일 때만 원본 뷰를 실행하는 래퍼
    """

    @wraps(f)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not _web_push_enabled():
            return jsonify(
                {"success": False, "data": None, "error": "web_push_disabled"}
            ), 404
        return f(*args, **kwargs)

    return wrapper
