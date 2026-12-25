"""revert_gate.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Union

from flask import g, jsonify, request

from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    can_revert_completed,
)

#: 거절 글 — 한 문장, 또는 요청 몸(JSON)을 받아 글을 고르는 함수([보류] · [보류 해제]처럼 한 길이 두 단추일 때)
Message = Union[str, Callable[[dict], str]]


def lead_or_admin_required(message: Message, *, allow: Callable[[Any], bool] = can_revert_completed
                           ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """반장 · 관리자만 지나는 데코레이터 — 그 밖(파트 계정 · 파트도 반장도 아닌 생산팀)은 403 ``LEAD_REQUIRED`` + ``message``.

    Args:
        message: 거절 글(해요체 한 문장 — 단추 이름이 든 글) 또는 요청 몸을 받아 그 글을 돌려주는 함수.
        allow: 지나는 사람 판정(기본 :func:`can_revert_completed`, [제작 완료]는 ``can_complete_order``).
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
