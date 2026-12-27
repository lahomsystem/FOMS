"""제작 단계 주소가 함께 쓰는 권한 데코레이터와 요청 읽기."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import request, session

from foms.areas.production_base.service.write_access import (
    PRODUCTION_ACK_DENIED_MESSAGE,
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_ack_production_change,
    can_write_production,
)
from foms.areas.production_steps.routes.answers import refused
from foms.core.auth import get_user_by_id

View = Callable[..., Any]


def _allow_only(view: View, allowed: Callable[[Any], bool], denied_message: str) -> View:
    """로그인하지 않았으면 401, ``allowed`` 가 아니면 403 으로 막는다."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return refused(401, "로그인이 필요해요.")
        if allowed(user):
            return view(*args, **kwargs)
        return refused(403, denied_message)

    return wrapped


def production_steps_edit_required(f: View) -> View:
    """관리자와 생산팀만 지나는 데코레이터."""
    return _allow_only(f, can_write_production, PRODUCTION_WRITE_DENIED_MESSAGE)


def production_change_ack_required(f: View) -> View:
    """[확인했어요] 데코레이터. 주문을 바꾸지 않는 개인 기록이라 생산 화면을 보는 사람은 모두 지난다."""
    return _allow_only(f, can_ack_production_change, PRODUCTION_ACK_DENIED_MESSAGE)


def idempotency_key_of(body: dict[str, Any]) -> str | None:
    """같은 요청이 다시 왔는지 가리는 키. 헤더를 먼저 보고 64자까지만 쓴다. 없으면 None 이고 되풀이를 가리지 않는다."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None
