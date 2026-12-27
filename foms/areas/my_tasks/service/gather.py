"""할 일과 일정을 만드는 데 필요한 것을 한 번에 읽어 온다.

주문이 늘어도 조회 수는 그대로다. 묶음을 만드는 쪽은 여기서 읽은 것만 보고 다시 조회하지 않는다.
"""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session, scoped_session
from sqlalchemy.orm.attributes import set_committed_value

from foms.areas.my_tasks.queries.days import measured_days, schedule_rows
from foms.areas.my_tasks.queries.documents import RowWords, row_words, sales_owners, whole_orders
from foms.areas.my_tasks.queries.mine import MineOrder, my_orders
from foms.areas.my_tasks.service.days import OrderDays, next_day, order_days, real_days
from foms.areas.my_tasks.service.stages import before_done, before_drawing, being_drawn
from foms.services.orders.drawing_customer_sent_state import load_send_records
from foms.services.orders.glance_rules import business_window_dates
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.orders.sales_delivery_link import STATUS_ASSIGNED, derive_display_state, read_link
from models import Order, OrderEvent, OrderScheduleDate, OrderShareToken

__all__ = ["Gathered", "gather"]

#: 홈의 '잔금 미수 · 시공 임박'과 같은 기간. 10일 안에서 3영업일까지다.
_PAY_BUSINESS_DAYS = 3
_PAY_WINDOW_DAYS = 10

#: 이보다 오래된 일은 접어 두거나 빼서, 오래된 주문이 지금 할 일을 가리지 않게 한다.
_MONTH = datetime.timedelta(days=30)

#: 문서에서 이 칸들은 묶음이어야 한다. 옛 주문에는 글이 들어 있기도 해서 그런 칸은 비운다.
_SECTIONS = (
    "parties", "site", "schedule", "shipment", "workflow", "payment", "totals", "pricing",
    "as_drawing", "as_lifecycle", "assignments", "production",
)
#: 이 칸들은 목록이어야 한다.
_LISTS = ("items", "drawing_transfer_history", "drawing_current_files")


@dataclass(frozen=True)
class Gathered:
    """읽어 온 것.

    Attributes:
        now: 지금 시각(한국 시각).
        mine: 내 주문 전부.
        orders: 문서째 읽은 주문. AS 가 열렸거나, 고객 컨펌을 기다리거나, 고객 줄이 나올 주문이다.
        days: 주문마다 시공 · 실측 · AS 가는 날. 내 주문은 모두 들어 있다.
        words: 줄에 적을 이름 · 전화 · 주소 · 품목. 화면에 나올 수 있는 주문은 모두 들어 있다.
        records: 고객 컨펌을 기다리는 주문의 보낸 기록과 링크.
        owners: 고객 컨펌을 기다리는 주문의 지정된 영업 담당 번호.
        pay_days: 잔금을 챙길 시공일들.
    """

    user: Any
    now: datetime.datetime
    mine: list[MineOrder]
    orders: Mapping[int, Order]
    days: Mapping[int, OrderDays]
    words: Mapping[int, RowWords]
    records: Mapping[int, tuple[list[OrderEvent], list[OrderShareToken]]]
    owners: Mapping[int, set[int]]
    pay_days: frozenset[str]

    @property
    def today(self) -> datetime.date:
        """한국 날짜로 오늘."""
        return self.now.date()

    @property
    def soon(self) -> str:
        """시공일이 이날까지면 코앞이다. 이보다 멀면 아직 여유가 있다."""
        return max(self.pay_days, default=self.today.isoformat())

    @property
    def month_ago(self) -> str:
        """한 달 전. 이날부터 있었던 일만 최근 일로 본다."""
        return (self.today - _MONTH).isoformat()


def gather(db: Session | scoped_session, user: Any, now: datetime.datetime) -> Gathered:
    """내 주문과 거기 딸린 것을 읽는다. 조회는 모두 여덟 번이고, 읽을 것이 없는 조회는 하지 않는다."""
    mine = my_orders(db, user)
    rows = schedule_rows(db, [one.id for one in mine])
    pay_days = frozenset(
        business_window_dates(
            now.date(), max_business_days=_PAY_BUSINESS_DAYS, window_days=_PAY_WINDOW_DAYS
        )
    )
    since, today = (now.date() - _MONTH).isoformat(), now.date().isoformat()
    orders = whole_orders(
        db, [one.id for one in mine if _needs_document(one, rows.get(one.id, ()), since, today)]
    )
    for order in orders.values():
        set_committed_value(order, "structured_data", _tidy(order.structured_data))
        set_committed_value(order, "schedule_dates", rows.get(order.id, []))
    handed = _handed_days(db, [orders[one.id] for one in mine if one.as_open])
    remake = remake_enabled()
    days = {
        one.id: order_days(
            one,
            rows.get(one.id, ()),
            orders.get(one.id),
            handed.get(one.id, ()),
            today=today,
            remake=remake,
        )
        for one in mine
    }
    confirm_ids = [one.id for one in mine if one.awaits_confirm]
    return Gathered(
        user=user,
        now=now,
        mine=mine,
        orders=orders,
        days=days,
        words=_words(db, mine, orders, days, today),
        records=load_send_records(db, confirm_ids),
        owners=sales_owners(db, confirm_ids),
        pay_days=pay_days,
    )


def _needs_document(
    one: MineOrder, rows: Sequence[OrderScheduleDate], since: str, today: str
) -> bool:
    """문서를 통째로 봐야 하는 주문인지. 고객 줄이 나올 주문은 단계마다 끝난 날과 남은 잔금을 문서에서 읽는다.

    Args:
        since: 시공이 끝난 주문은 이날 시공한 것부터, 실측만 다녀온 주문은 이날 실측한 것부터 본다.
    """
    if one.as_open or one.awaits_confirm or being_drawn(one) or before_done(one):
        return True
    builds = real_days(row.date for row in rows if row.kind != "measurement")
    if builds and (builds[-1] >= since or before_drawing(one)):
        return True
    if not before_drawing(one):
        return False
    measured = real_days(row.date for row in rows if row.kind == "measurement")
    return not measured or since <= measured[-1] < today


def _tidy(doc: Any) -> dict[str, Any]:
    """꼴이 어긋난 칸을 비운 문서. 주문 하나가 잘못돼 목록 전체가 실패하지 않게 한다."""
    if not isinstance(doc, dict):
        return {}
    wrong = [key for key in _SECTIONS if key in doc and not isinstance(doc[key], dict)]
    wrong += [key for key in _LISTS if key in doc and not isinstance(doc[key], list)]
    return {key: value for key, value in doc.items() if key not in wrong} if wrong else doc


def _handed_days(
    db: Session | scoped_session, orders: Iterable[Order]
) -> dict[int, list[str]]:
    """AS 가 열린 주문마다 영업이 물건을 전하러 가는 날. 함께 가기로 한 실측 주문의 지금 실측일이다."""
    refs: dict[int, int] = {}
    for order in orders:
        doc = order.structured_data
        link = read_link(doc) or {}
        ref_id = link.get("ref_order_id")
        if derive_display_state(doc) == STATUS_ASSIGNED and isinstance(ref_id, int):
            refs[order.id] = ref_id
    measured = measured_days(db, set(refs.values()))
    return {order_id: measured.get(ref_id, []) for order_id, ref_id in refs.items()}


def _words(
    db: Session | scoped_session,
    mine: Sequence[MineOrder],
    orders: Mapping[int, Order],
    days: Mapping[int, OrderDays],
    today: str,
) -> dict[int, RowWords]:
    """화면에 나올 수 있는 주문의 이름 · 전화 · 주소 · 품목. 문서째 읽은 주문은 다시 읽지 않는다."""
    rest = [
        one.id
        for one in mine
        if one.id not in orders
        and (before_drawing(one) or before_done(one) or next_day(days[one.id].measurement, today))
    ]
    words = row_words(db, rest)
    words.update({order.id: _words_in(order) for order in orders.values()})
    return words


def _words_in(order: Order) -> RowWords:
    doc = order.structured_data
    customer = _section(doc.get("parties"), "customer")
    site = _section(doc, "site")
    return RowWords(
        name=str(customer.get("name") or order.customer_name or ""),
        phone=str(customer.get("phone") or order.phone or ""),
        address=str(site.get("address_full") or site.get("address_main") or order.address or ""),
        items=doc.get("items"),
    )


def _section(doc: Any, key: str) -> dict[str, Any]:
    section = doc.get(key) if isinstance(doc, dict) else None
    return section if isinstance(section, dict) else {}
