"""네이버 처리 주소가 함께 쓰는 요청 읽기와 답 만들기."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import request, session

from foms.areas.naver_act.service.saving import Refused
from foms.core.answers import refused
from foms.core.auth import current_user
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["answers_refusal", "asked", "asked_order_id", "asked_text", "need_workbench", "viewer_is_admin"]


def answers_refusal(view: Callable[..., Any]) -> Callable[..., Any]:
    """주소 함수가 낸 :class:`Refused` 를 까닭이 담긴 답으로 바꾼다."""
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        try:
            return view(*args, **kwargs)
        except Refused as refusal:
            return refused(refusal.error, refusal.status)
    return wrapped


def need_workbench(error: str) -> None:
    """작업대를 쓸 수 없는 사람이면 ``error`` 를 담아 403 으로 막는다."""
    if not is_naver_workbench_enabled(session.get("user_id")):
        raise Refused(error, 403)


def viewer_is_admin() -> bool:
    """누른 사람이 관리자인지 DB 의 역할로 본다. 쿠키의 역할은 강등된 뒤에도 옛 값이라 쓰지 않는다."""
    return (getattr(current_user(), "role", None) or "").strip().upper() == "ADMIN"


def asked() -> dict[str, Any]:
    """요청의 JSON 본문. 없거나 못 읽으면 빈 dict."""
    return request.get_json(silent=True) or {}


def asked_text(payload: dict[str, Any], name: str, limit: int) -> str:
    """사람이 적은 글. 앞뒤 빈칸을 떼고 ``limit`` 글자까지만 받는다."""
    return str(payload.get(name) or "").strip()[:limit]


def asked_order_id(payload: dict[str, Any], missing: str) -> int:
    """고른 주문 번호. 없거나 숫자가 아니면 ``missing`` 을 담아 400 으로 막는다."""
    try:
        order_id = int(payload.get("order_id") or 0)
    except (TypeError, ValueError):
        order_id = 0
    if order_id <= 0:
        raise Refused(missing)
    return order_id
