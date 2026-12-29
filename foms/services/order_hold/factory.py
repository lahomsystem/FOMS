"""공장의 옛 보류 주소(``production/hold``)를 새 보류 규칙으로 처리한다.

주문 보류를 켜면 공장 화면은 새 보류 창을 쓴다. 이 길은 스위치를 켜기 전에 열어 둔 화면이 그대로 누를 때만 쓰인다.
"""

from __future__ import annotations

import datetime
from typing import Any

from flask import Response

from foms.core.answers import refused
from foms.core.clock import get_today_kst
from foms.core.order_doc import read_doc
from foms.services.order_hold.commands import put_on_hold, release
from foms.services.order_hold.schemas import REASON_LIMIT, HoldAsk, HoldChanged, HoldInputError, HoldRefused, ReleaseAsk
from foms.services.order_hold.settle import Actor
from foms.services.order_hold.view import DEFAULT_WAIT
from models import Order, User

#: 옛 창에는 확인 담당을 고르는 칸이 없다. 공장이 건 보류는 공장이 다시 확인한다.
FACTORY = {"kind": "team", "id": "PRODUCTION"}
#: 보류하지 못했을 때 나는 오류.
HOLD_ERRORS = (HoldChanged, HoldInputError, HoldRefused)


def hold_from_factory(db: Any, order: Order, user: User, active: bool, reason: str) -> dict[str, Any]:
    """주문 전체를 보류하거나 푼다. 공장 화면이 받을 보류 값을 돌려준다. 저장(commit)은 부르는 쪽이 한다.

    Raises:
        HoldInputError: 까닭을 고르지 않았거나 너무 길다.
        HoldChanged: 이미 보류했거나 이미 풀었다.
        HoldRefused: 보류할 수 없는 단계다.
    """
    actor, version = Actor(user, is_partner=False), order.mutation_version
    if not active:
        release(db, order.id, actor, ReleaseAsk(version, items=None, date=None))
    elif not reason:
        raise HoldInputError("보류하는 까닭을 먼저 골라 주세요.")
    elif len(reason) > REASON_LIMIT:
        raise HoldInputError(f"보류하는 까닭은 {REASON_LIMIT}자까지 적을 수 있습니다.")
    else:
        day: datetime.date = get_today_kst() + DEFAULT_WAIT
        put_on_hold(db, order.id, actor, HoldAsk(version, reason, FACTORY, day.isoformat(), items=None, memo="", clears_date=False))
    return (read_doc(order.structured_data).get("production") or {}).get("hold") or {"active": active}


def refuse_hold(exc: Exception) -> tuple[Response, int]:
    """보류하지 못한 까닭을 공장 화면의 답으로 바꾼다."""
    if isinstance(exc, HoldChanged):
        return refused("그사이 이 주문이 바뀌었습니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
    return refused(str(exc), 409 if isinstance(exc, HoldRefused) else 400)
