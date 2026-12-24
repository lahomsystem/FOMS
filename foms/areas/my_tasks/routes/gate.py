"""'내 할 일' 주소의 문지기."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Response, make_response

from foms.areas.my_tasks.service.access import enabled, shown_to
from foms.core.answers import refused
from foms.core.auth import current_user, login_required

__all__ = ["for_sales"]


def for_sales(view: Callable[..., Any]) -> Callable[..., Response]:
    """영업팀과 관리자에게만 답한다. 스위치를 껐으면 없는 주소처럼 답한다.

    답에는 고객의 이름과 전화가 들어 있어, 브라우저가 남겨 두지 못하게 한다.
    """

    @wraps(view)
    def answer(*args: Any, **kwargs: Any) -> Any:
        if not enabled():
            return refused("찾을 수 없습니다.", 404)
        if not shown_to(current_user()):
            return refused("영업 담당자만 볼 수 있습니다.", 403)
        return view(*args, **kwargs)

    @wraps(view)
    def guarded(*args: Any, **kwargs: Any) -> Response:
        response = make_response(login_required(answer)(*args, **kwargs))
        response.headers["Cache-Control"] = "private, no-store"
        return response

    return guarded
