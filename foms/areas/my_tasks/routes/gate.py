"""'내 할 일' 주소의 문지기."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Response, make_response

from foms.areas.my_tasks.service.access import enabled, has_orders, shown_to
from foms.core.answers import refused
from foms.core.auth import current_user, login_required

__all__ = ["for_readers", "for_sales"]


def _only_for(allowed: Callable[[Any], bool], refusal: str) -> Callable[[Callable[..., Any]], Callable[..., Response]]:
    """정한 사람에게만 답한다. 스위치를 껐으면 없는 주소처럼 답한다.

    답에는 고객의 이름과 전화가 들어 있어, 브라우저가 남겨 두지 못하게 한다.
    """

    def guard(view: Callable[..., Any]) -> Callable[..., Response]:
        @wraps(view)
        def answer(*args: Any, **kwargs: Any) -> Any:
            if not enabled():
                return refused("찾을 수 없습니다.", 404)
            if not allowed(current_user()):
                return refused(refusal, 403)
            return view(*args, **kwargs)

        @wraps(view)
        def guarded(*args: Any, **kwargs: Any) -> Response:
            response = make_response(login_required(answer)(*args, **kwargs))
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return guarded

    return guard


#: 주문을 다루는 주소: 영업팀과 관리자에게만 답한다.
for_sales = _only_for(has_orders, "영업 담당자만 볼 수 있습니다.")
#: 목록을 보는 주소: 시공비 문의에 답하는 회계팀에게도 답한다.
for_readers = _only_for(shown_to, "영업팀과 회계팀만 볼 수 있습니다.")
