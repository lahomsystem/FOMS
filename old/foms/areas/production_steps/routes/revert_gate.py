"""반장과 관리자만 누를 수 있는 단추를 지키는 데코레이터."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Union

from flask import g, jsonify, request

from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    can_revert_completed,
)

#: 거절 글. 한 주소에 단추가 둘이면 요청 내용을 받아 글을 고르는 함수를 쓴다.
Message = Union[str, Callable[[dict], str]]


def lead_or_admin_required(message: Message, *, allow: Callable[[Any], bool] = can_revert_completed
                           ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """반장과 관리자만 지나는 데코레이터. 그 밖은 403 ``LEAD_REQUIRED`` 와 ``message`` 로 막는다.

    Args:
        message: 거절 글, 또는 요청 내용을 받아 그 글을 돌려주는 함수.
        allow: 지나도 되는 사람인지 판정하는 함수.
    """

    def decorate(f: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(f)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if allow(getattr(g, "current_user", None)):
                return f(*args, **kwargs)
            body = request.get_json(silent=True) if callable(message) else None
            text = message(body if isinstance(body, dict) else {}) if callable(message) else message
            return jsonify({"success": False, "code": LEAD_ONLY_STEPS_CODE, "message": text}), 403

        return wrapped

    return decorate
