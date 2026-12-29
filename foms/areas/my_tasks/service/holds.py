"""오늘 다시 확인할 보류와, 확인할 날이 지난 보류."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.queries.holds import orders_to_check
from foms.areas.my_tasks.schemas import HoldCheck
from foms.areas.my_tasks.service.days import near_day, real_days
from foms.areas.my_tasks.service.gather import Gathered
from foms.core.order_doc import read_doc
from foms.services.order_hold.access import enabled, staff_can_change
from foms.services.order_hold.due import due_hold
from foms.services.order_hold.notice_text import customer_of
from foms.services.order_hold.reasons import SALES, stage_team
from foms.services.order_hold.view import show_hold
from foms.services.orders.glance_rules import items_label
from foms.services.orders.item_construction_done import order_construction_dates
from models import Order

__all__ = ["holds"]


def holds(db: Session | scoped_session, got: Gathered) -> list[HoldCheck]:
    """내가 다시 확인할 보류. 확인할 날이 이른 것부터 선다. 주문 보류를 켜지 않았으면 조회하지 않는다."""
    if not enabled():
        return []
    today, mine = got.today.isoformat(), {one.id for one in got.mine}
    return [
        _row(got, order, today)
        for order in orders_to_check(db, today)
        if _is_mine(got.user, order, due_hold(order, today), mine)
    ]


def _is_mine(user: Any, order: Order, hold: dict[str, Any], mine: set[int]) -> bool:
    """내가 확인 담당인지. 영업팀이 확인하기로 한 보류는 그 주문을 맡은 영업의 할 일이다."""
    if not hold:
        return False
    owner = hold.get("owner") or {}
    if owner.get("kind") == "user":
        return owner.get("id") == user.id
    team = owner.get("id") if owner else stage_team(order)
    return team == SALES and order.id in mine


def _row(got: Gathered, order: Order, today: str) -> HoldCheck:
    doc = order.structured_data
    shown = show_hold(doc, order.status)
    customer = read_doc(read_doc(doc.get("parties")).get("customer"))
    return HoldCheck(
        id=order.id,
        name=customer_of(order),
        phone=str(customer.get("phone") or order.phone or ""),
        item=items_label(doc),
        reason=shown["reason"],
        only=shown["items"],
        memo=shown["memo"],
        check_date=shown["check_date"],
        late=shown["check_date"] < today,
        due=near_day(real_days(order_construction_dates(doc)), today),
        can=staff_can_change(got.user),
    )
