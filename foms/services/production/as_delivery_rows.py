"""생산 첫 화면 날짜 탭 'AS · 영업/택배' 묶음에 설 주문과 전달하는 날(사장님 2026-12-28 "생산 탭 > AS 영업 택배 섹션을 별도 만들어서").

영업/택배 전달 AS 는 출고 표에 안 떠서 그 규칙을 따르던 생산 탭에도 없었다. 공장은 전달할 물건을 만들거나 챙겨야 하므로 따로 세운다.
도면이 없어도 세우고, 전달을 마친 건은 뺀다. 출고 · AS 어느 숫자에도 넣지 않는다(출고 탭과 숫자가 같아야 한다).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Iterable, NamedTuple, Optional

from sqlalchemy import and_, func

from foms.services.orders.as_axis_read import open_as_status_text
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.sales_delivery_link import (
    METHOD_PARCEL,
    STATUS_ASSIGNED,
    STATUS_DELIVERED,
    derive_display_state,
    read_link,
)
from foms.services.production.as_nodate_rows import OPEN_STATUSES
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.ship_dates import PANE_PAST, due_day, pane_key
from foms.services.shipment_dashboard_helpers import (
    SALES_DELIVERY_TRUE_VALUES,
    extract_as_visit_dates,
    is_sales_delivery_order,
)
from models import Order, OrderScheduleDate


#: 전달하는 날이 없을 때 날 칸에 적는 글.
PARCEL_WORD = "택배"
NO_DAY_WORD = "전달일 미정"


class Handed(NamedTuple):
    """영업에게 배정한 전달 — 함께 가는 실측 주문의 지금 실측일과 가져가는 사람."""

    day: Optional[datetime.date]
    who: str


def delivery_candidate_clause() -> Any:
    """후보 주문 SQL 조건 — 열린 AS 상태이고 영업/택배로 나눈 주문."""
    flag = func.lower(func.coalesce(Order.structured_data[("shipment", "sales_delivery")].as_string(), "false"))
    return and_(Order.status.in_(OPEN_STATUSES), flag.in_(SALES_DELIVERY_TRUE_VALUES))


def is_delivery_as(order: Any) -> bool:
    """묶음에 설 주문인가. AS 가 열려 있고 영업/택배 건이며 아직 전달을 마치지 않았다."""
    return (bool(open_as_status_text(order)) and is_sales_delivery_order(order)
            and derive_display_state(order.structured_data) != STATUS_DELIVERED)


def _date(text: Any) -> Optional[datetime.date]:
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def read_handed(db: Any, user: Any, orders: Iterable[Any]) -> dict[int, Handed]:
    """영업에게 배정한 주문마다 전달하는 날과 사람. 배정한 주문이 있을 때만 쿼리 1.

    날은 배정할 때 적어 둔 값이 아니라 실측 주문의 지금 실측일이다. AS 탭처럼 가장 이른 날을 쓴다.
    '내 주문만' 보는 프리랜서에게는 읽을 수 없는 실측 주문의 날과 사람을 내주지 않는다.
    """
    links: dict[int, dict[str, Any]] = {}
    for order in orders:
        link = read_link(order.structured_data) or {}
        if is_delivery_as(order) and derive_display_state(order.structured_data) == STATUS_ASSIGNED and isinstance(link.get("ref_order_id"), int):
            links[order.id] = link
    refs = {link["ref_order_id"] for link in links.values()}
    if production_home_mine_only(user):
        refs = {ref for ref in refs if user_can_read_order(user, SimpleNamespace(id=ref, partner_org_id=None))}
    if not refs:
        return {}
    days = dict(db.query(OrderScheduleDate.order_id, func.min(OrderScheduleDate.date))
                .join(Order, Order.id == OrderScheduleDate.order_id)
                .filter(OrderScheduleDate.order_id.in_(refs), OrderScheduleDate.kind == "measurement", Order.active_filter())
                .group_by(OrderScheduleDate.order_id).all())
    return {order_id: Handed(_date(days.get(link["ref_order_id"])), str(link.get("ref_manager") or "").strip())
            for order_id, link in links.items() if link["ref_order_id"] in refs}


def delivery_day(order: Any, handed: Optional[Handed], today: datetime.date) -> Optional[datetime.date]:
    """전달하는 날. 배정한 실측일이 먼저고, 없으면 AS 방문일이다. 택배는 날이 없다."""
    if derive_display_state(order.structured_data) == METHOD_PARCEL:
        return None
    if handed is not None and handed.day is not None:
        return handed.day
    return due_day(filter(None, map(_date, extract_as_visit_dates(order))), today)


def delivery_fields(order: Any, handed: Optional[Handed], day: Optional[datetime.date], today: datetime.date) -> dict[str, Any]:
    """AS 줄에 덧붙일 칸.

    Returns:
        ``as_every_day`` 는 날짜 장마다 보일 줄이라는 뜻이다. 전달하는 날이 없거나, 지난 지 7일이 넘어 설 장이 없는 줄이다.
        ``due_word`` · ``due_none`` 은 날 칸의 머리와 날이 없을 때 글, ``hand_none`` 은 가져갈 사람을 아직 안 정했다는 뜻이다.
    """
    state = derive_display_state(order.structured_data)
    return {
        "as_delivery": True, "as_every_day": day is None or pane_key(day, today) == PANE_PAST, "due_word": "전달",
        "due_none": "" if day else PARCEL_WORD if state == METHOD_PARCEL else NO_DAY_WORD,
        "hand_who": handed.who if handed else "", "hand_none": state == "unassigned",
    }
