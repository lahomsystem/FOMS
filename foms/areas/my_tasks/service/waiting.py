"""도면팀이 그리고 있어 도면을 기다리는 주문."""

from __future__ import annotations

import datetime

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Waiting
from foms.areas.my_tasks.service.ages import age_of, begun, server_moment
from foms.areas.my_tasks.service.drawing_rounds import last_request, open_as_round
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.stages import being_drawn
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.orders.as_drawing import (
    STATUS_CONFIRMED,
    STATUS_IN_PROGRESS,
    STATUS_RETURNED,
    STATUS_WAITING,
)
from models import Order

__all__ = ["waiting"]

_AS_BEING_DRAWN = (STATUS_WAITING, STATUS_IN_PROGRESS, STATUS_RETURNED)


def waiting(got: Gathered) -> list[Waiting]:
    """도면팀에 가 있는 주문. 오래된 것부터 서고, 언제부터인지 모르는 것은 맨 위다."""
    rows: list[tuple[float, Waiting]] = []
    for one in got.mine:
        starts = _starts(one, got.orders.get(one.id))
        if not starts:
            continue
        since = min((start for start in starts if start is not None), default=None)
        age = age_of(since, got.now)
        row = Waiting(
            id=one.id, name=got.words[one.id].name, days=age.days, just_now=age.just_now
        )
        rows.append((begun(since), row))
    rows.sort(key=lambda row: row[0])
    return [row for _, row in rows]


def _starts(one: MineOrder, order: Order | None) -> list[datetime.datetime | None]:
    """도면팀이 그리기 시작한 시각들. 원래 도면과 AS 도면을 함께 그리면 둘이고, 그리지 않으면 비어 있다."""
    if order is None:
        return []
    starts = []
    if being_drawn(one):
        starts.append(_drawing_start(one, order))
    now_round = open_as_round(order) if one.as_open else None
    if now_round is not None and now_round.get("status") in _AS_BEING_DRAWN:
        asked = parse_datetime_utc(last_request(now_round.get("history")).get("at"))
        starts.append(asked or parse_datetime_utc(now_round.get("opened_at")))
    return starts


def _drawing_start(one: MineOrder, order: Order) -> datetime.datetime | None:
    """원래 도면을 다시 그리기 시작한 시각. 알 수 없으면 지금 단계가 된 시각으로 본다."""
    doc = order.structured_data
    start = None
    if one.drawn == STATUS_RETURNED:
        start = parse_datetime_utc(last_request(doc.get("drawing_transfer_history")).get("at"))
    elif one.drawn == STATUS_CONFIRMED:
        start = server_moment(doc.get("drawing_confirmed_at"))
    return start or parse_datetime_utc(one.stage_at)
