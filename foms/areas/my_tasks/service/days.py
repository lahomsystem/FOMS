"""주문마다 시공 · 실측 · AS 가는 날을 추린다. 출고 화면이 그리는 것과 같은 날이다."""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Sequence
from typing import NamedTuple

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.services.orders.as_late_day import is_as_day_after_construction
from foms.services.production.ship_dates import PANE_PAST, pane_key
from foms.services.shipment_dashboard_helpers import is_sales_delivery_order
from foms.services.shipment_read_model import as_row_days
from models import Order, OrderScheduleDate

__all__ = ["OrderDays", "by_day", "last_day", "near_day", "next_day", "order_days", "real_days", "visit_day"]


class OrderDays(NamedTuple):
    """주문 한 건의 날들. 모두 `YYYY-MM-DD` 이고 이른 날부터 선다. 지난 날도 들어 있다.

    Attributes:
        construction: 시공하러 가는 날. 재시공으로 다시 가는 날도 넣는다.
        measurement: 실측하는 날.
        visits: 시공팀이 AS 하러 가는 날. AS 가 열려 있을 때만 있다.
        delivery: 영업이 AS 물건을 전하러 가는 날. 아직 전하지 않았을 때만 있다.
        installed: 처음 시공한 날. AS 가 열려 시공 줄이 안 나오는 주문에도 남아 있다.
    """

    construction: tuple[str, ...] = ()
    measurement: tuple[str, ...] = ()
    visits: tuple[str, ...] = ()
    delivery: tuple[str, ...] = ()
    installed: tuple[str, ...] = ()


def real_days(values: Iterable[object]) -> tuple[str, ...]:
    """날짜로 읽히는 것만 이른 날부터. 날짜 칸에는 '추후통보' 같은 글도 들어 있다."""
    days = set()
    for value in values:
        try:
            days.add(datetime.date.fromisoformat(str(value or "").strip()).isoformat())
        except ValueError:
            continue
    return tuple(sorted(days))


def next_day(days: Sequence[str], today: str) -> str:
    """오늘 이후 가장 가까운 날. 없으면 빈 글이다."""
    return next((day for day in days if day >= today), "")


def last_day(days: Sequence[str], today: str) -> str:
    """마지막으로 지난 날. 없으면 빈 글이다."""
    return next((day for day in reversed(days) if day < today), "")


def near_day(days: Sequence[str], today: str) -> str:
    """오늘 이후 가장 가까운 날. 없으면 마지막으로 지난 날이고, 날이 하나도 없으면 빈 글이다."""
    return next_day(days, today) or last_day(days, today)


def by_day(day: str) -> tuple[bool, str]:
    """이른 날부터 세울 때 쓰는 값. 아직 안 정한 날은 맨 뒤다."""
    return (not day, day)


def visit_day(days: OrderDays, today: datetime.date) -> str:
    """AS 방문일. 오늘 이후 가장 가까운 날이고, 없으면 지난 7일 안의 방문일이다."""
    coming = next_day(days.visits, today.isoformat())
    if coming:
        return coming
    last = last_day(days.visits, today.isoformat())
    if last and pane_key(datetime.date.fromisoformat(last), today) != PANE_PAST:
        return last
    return ""


def order_days(
    mine: MineOrder,
    rows: Sequence[OrderScheduleDate],
    order: Order | None,
    handed: Iterable[str],
    *,
    today: str,
    remake: bool,
) -> OrderDays:
    """일정 줄을 종류별 날로 나눈다.

    Args:
        rows: 이 주문의 일정 줄 전부.
        order: 문서째 읽은 주문. AS 가 열려 있는 주문은 반드시 준다.
        handed: 영업이 AS 물건을 전하러 가기로 한 날.
        remake: 재시공 스위치가 켜졌는지.
    """
    built = _of_kind(rows, "construction")
    goes = mine.as_open and order is not None and not is_sales_delivery_order(order)
    moved = _moved_to_as(order, built, today) if order is not None and goes else set()
    installed = built - moved
    again = _of_kind(rows, "remake_visit") if remake and mine.remake_line else set()
    return OrderDays(
        construction=tuple(sorted((installed if mine.install_line else set()) | again)),
        measurement=() if mine.self_measured else tuple(sorted(_of_kind(rows, "measurement"))),
        visits=tuple(sorted(moved | (_of_kind(rows, "as_visit") if goes else set()))),
        delivery=real_days(handed),
        installed=tuple(sorted(installed)),
    )


def _of_kind(rows: Sequence[OrderScheduleDate], kind: str) -> set[str]:
    return set(real_days(row.date for row in rows if row.kind == kind))


def _moved_to_as(order: Order, built: set[str], today: str) -> set[str]:
    """시공일로 적혀 있지만 AS 하러 가는 날. 시공을 마친 뒤 다시 잡은 시공일은 출고 화면도 AS 로 본다.

    옛 주문은 출고 화면이 시공일을 모두 AS 로 그린다. 지난 날 가운데 처음 시공한 날은 AS 로 간 날이 아니어서 뺀다.
    """
    doc = order.structured_data
    return {
        day
        for day in as_row_days(order, built)
        if day >= today or is_as_day_after_construction(doc, day)
    }
