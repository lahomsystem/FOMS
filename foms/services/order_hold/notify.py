"""알릴 보류를 적어 둔다. 보내는 일은 저장이 끝난 뒤 ``tell.py`` 가 한다.

전이 엔진이 이 파일을 부르므로, 여기서는 알림을 만들고 보내는 코드를 가져다 쓰지 않는다.
"""

from __future__ import annotations

from flask import g, has_request_context

from foms.services.order_hold.schemas import HELD_EVENT, ITEMS_RELEASED_EVENT, RELEASED_EVENT
from models import OrderEvent

_TOLD_EVENTS = (HELD_EVENT, RELEASED_EVENT, ITEMS_RELEASED_EVENT)


def note(event: OrderEvent) -> None:
    """보류했거나 푼 이력을 이 요청에 적어 둔다. 더 기다리거나 보류한 채 넘긴 것은 알리지 않는다."""
    if has_request_context() and event.event_type in _TOLD_EVENTS:
        g.setdefault("order_hold_events", []).append(event)


def take_noted() -> list[OrderEvent]:
    """적어 둔 이력을 꺼내고 비운다."""
    return g.pop("order_hold_events", [])
