"""로그인한 프리랜서와, 그 사람이 이 로그인에서 만든 견적 번호를 세션에서 읽는다.

새 견적은 주문에 잇기 전까지 주인이 누구인지 DB 에 남지 않는다. 그래서 만든 번호를 세션에 적어 둔다.
"""
from __future__ import annotations

from flask import session

from foms.areas.estimate.service.freelancer import Freelancer, positive_number
from foms.core.auth import current_user
from foms.services.auth.freelancer_scope import is_freelancer_user

_KEY = "fcomm_wdc_estimates"
_MOST = 50


def current_freelancer() -> Freelancer | None:
    """지금 로그인한 사람이 켜진 프리랜서면 그 사람. 직원이면 None 이다."""
    user = current_user()
    if not is_freelancer_user(user):
        return None
    numbers = (positive_number(value) for value in _saved_numbers(user.id))
    return Freelancer(user, frozenset(number for number in numbers if number))


def remember_created(freelancer: Freelancer, estimate_id: int) -> None:
    """방금 만든 견적 번호를 적어 둔다. 쿠키가 넘치지 않게 최근 50개만 남긴다."""
    user_id = freelancer.user.id
    session[_KEY] = {"u": user_id, "ids": [*_saved_numbers(user_id), estimate_id][-_MOST:]}


def _saved_numbers(user_id: int) -> list[int]:
    """같은 브라우저에서 다른 사람으로 바꿔 들어왔으면 앞사람 것은 버린다."""
    saved = session.get(_KEY)
    numbers = saved.get("ids") if isinstance(saved, dict) and saved.get("u") == user_id else None
    return numbers if isinstance(numbers, list) else []
