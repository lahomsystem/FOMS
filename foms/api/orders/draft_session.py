"""새 주문 화면의 초안을 브라우저(세션)마다 기억한다.

지금 쓰는 초안 하나와, 답을 기다리는 초안 몇 개(쓰다 말고 다른 손님 주문을 쓰기 시작한 것)를 따로 둔다.
주문 자료는 읽지도 고치지도 않는다. 번호가 아직 열린 초안인지는 부르는 쪽이 확인한다.
"""

from __future__ import annotations

from flask import session

CURRENT_KEY = "erp_draft_order_id"
WAITING_KEY = "erp_waiting_draft_ids"
#: 기다리는 초안은 새것부터 이만큼만 기억한다(세션은 쿠키에 담긴다).
MAX_WAITING = 3


def current_draft_id() -> int:
    """지금 쓰는 초안 번호. 없으면 0."""
    return int(session.get(CURRENT_KEY) or 0)


def known_draft_ids() -> list[int]:
    """이 브라우저가 기억하는 초안 번호. 지금 쓰는 것이 맨 앞이고, 기다리는 것은 새것부터."""
    ids = [current_draft_id(), *(int(i) for i in session.get(WAITING_KEY) or [])]
    return list(dict.fromkeys(i for i in ids if i > 0))


def _remember(current: int, waiting: list[int]) -> None:
    """지금 쓰는 초안과 기다리는 초안을 세션에 적는다. 바뀐 것이 없으면 쿠키를 다시 보내지 않게 그대로 둔다."""
    waiting = [i for i in waiting if i != current][:MAX_WAITING]
    if current != current_draft_id():
        if current:
            session[CURRENT_KEY] = current
        else:
            session.pop(CURRENT_KEY, None)
    if waiting != list(session.get(WAITING_KEY) or []):
        if waiting:
            session[WAITING_KEY] = waiting
        else:
            session.pop(WAITING_KEY, None)


def use_draft(order_id: int) -> None:
    """이 초안을 지금 쓰는 것으로 삼는다. 앞서 쓰던 초안은 기다리게 둔다."""
    _remember(order_id, known_draft_ids())


def hold_current_draft() -> None:
    """지금 쓰는 초안을 기다리게 두고 자리를 비운다."""
    _remember(0, known_draft_ids())


def forget_draft(order_id: int) -> None:
    """저장했거나 버린 초안을 잊는다."""
    waiting = [i for i in known_draft_ids() if i not in (order_id, current_draft_id())]
    _remember(0 if order_id == current_draft_id() else current_draft_id(), waiting)
