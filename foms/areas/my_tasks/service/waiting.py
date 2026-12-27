"""도면팀이 그리고 있어 도면을 기다리는 주문."""

from __future__ import annotations

import datetime
from typing import NamedTuple

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Waiting, WaitingKind
from foms.areas.my_tasks.service.ages import age_of, begun, server_moment
from foms.areas.my_tasks.service.days import by_day, near_day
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

__all__ = ["drawing_start", "waiting"]

_AS_BEING_DRAWN = (STATUS_WAITING, STATUS_IN_PROGRESS, STATUS_RETURNED)


class _Work(NamedTuple):
    """도면팀이 그리는 도면 하나.

    Attributes:
        due: 이 도면으로 가는 날. 시공 도면이면 시공일이고 AS 도면이면 AS 방문일이다. 미정이면 빈 글이다.
        since: 그리기 시작한 시각.
    """

    kind: WaitingKind
    due: str
    since: datetime.datetime | None


def waiting(got: Gathered) -> list[Waiting]:
    """도면팀에 가 있는 주문. 시공일이 빠른 것부터 서고 미정은 맨 뒤다. 시공일이 지난 주문은 뺀다.

    AS 도면은 시공일 대신 AS 방문일로 가른다. 날이 같으면 오래 그리고 있는 것이 먼저다.
    """
    rows: list[tuple[float, Waiting]] = []
    today = got.today.isoformat()
    for one in got.mine:
        works = [
            work
            for work in _works(got, one, got.orders.get(one.id), today)
            if not work.due or work.due >= today
        ]
        if not works:
            continue
        since = min((work.since for work in works if work.since is not None), default=None)
        nearest = min(works, key=lambda work: by_day(work.due))
        age = age_of(since, got.now)
        row = Waiting(
            id=one.id,
            name=got.words[one.id].name,
            days=age.days,
            just_now=age.just_now,
            kind=nearest.kind,
            due=nearest.due,
        )
        rows.append((begun(since), row))
    rows.sort(key=lambda row: (by_day(row[1]["due"]), row[0]))
    return [row for _, row in rows]


def _works(got: Gathered, one: MineOrder, order: Order | None, today: str) -> list[_Work]:
    """도면팀이 그리는 것들. 원래 도면과 AS 도면을 함께 그리면 둘이고, 그리지 않으면 비어 있다."""
    if order is None:
        return []
    days, works = got.days[one.id], []
    if being_drawn(one):
        due = near_day(days.construction, today)
        works.append(_Work("construction", due, drawing_start(one, order)))
    now_round = open_as_round(order) if one.as_open else None
    if now_round is not None and now_round.get("status") in _AS_BEING_DRAWN:
        asked = parse_datetime_utc(last_request(now_round.get("history")).get("at"))
        since = asked or parse_datetime_utc(now_round.get("opened_at"))
        works.append(_Work("as", near_day(days.visits, today), since))
    return works


def drawing_start(one: MineOrder, order: Order) -> datetime.datetime | None:
    """원래 도면을 다시 그리기 시작한 시각. 알 수 없으면 지금 단계가 된 시각으로 본다."""
    doc = order.structured_data
    start = None
    if one.drawn == STATUS_RETURNED:
        start = parse_datetime_utc(last_request(doc.get("drawing_transfer_history")).get("at"))
    elif one.drawn == STATUS_CONFIRMED:
        start = server_moment(doc.get("drawing_confirmed_at"))
    return start or parse_datetime_utc(one.stage_at)
