"""주문에 누가 담당으로 적혀 있는지 읽는다."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable
from typing import Any, NamedTuple

from sqlalchemy.orm import Session, scoped_session

from foms.services.orders.manager_names import order_manager_label
from models import Order, OrderAssignment, OrderFreelancerLink, User

__all__ = ["OwnerMarks", "active_users", "owner_marks"]


class OwnerMarks(NamedTuple):
    """주문 한 건에 적힌 담당.

    Attributes:
        written: 담당 칸에 적힌 글. 비었으면 빈 글이다.
        names: '내 주문'을 가를 때 보는 이름들(소문자).
        staff: 영업 담당으로 지정된 직원 번호. 주문을 등록할 때 저절로 적힌 담당은 뺀다.
        freelancers: 이 주문에 연결된 프리랜서 번호.
    """

    written: str
    names: frozenset[str]
    staff: frozenset[int]
    freelancers: frozenset[int]


def active_users(db: Session | scoped_session) -> list[User]:
    """쓰고 있는 계정 전부."""
    return db.query(User).filter(User.is_active.is_(True)).all()


def owner_marks(
    db: Session | scoped_session, order_ids: Collection[int]
) -> dict[int, OwnerMarks]:
    """주문마다 적힌 담당. 조회는 세 번이다."""
    if not order_ids:
        return {}
    assigned = _by_order(
        db.query(OrderAssignment.order_id, OrderAssignment.user_id).filter(
            OrderAssignment.order_id.in_(order_ids),
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
            OrderAssignment.source != "INITIAL_OWNER",
        )
    )
    linked = _by_order(
        db.query(OrderFreelancerLink.order_id, OrderFreelancerLink.user_id).filter(
            OrderFreelancerLink.order_id.in_(order_ids)
        )
    )
    doc = Order.structured_data
    rows = db.query(
        Order.id,
        Order.manager_name,
        doc[("parties", "manager")],
        doc[("workflow", "current_quest", "owner_person")].as_string(),
        doc[("assignments", "sales_assignee_user_ids")],
    ).filter(Order.id.in_(order_ids))
    return {
        order_id: OwnerMarks(
            written=order_manager_label({"parties": {"manager": manager}}, column),
            names=_names(column, manager, quest_owner),
            staff=frozenset(assigned[order_id] | _numbers(staff)),
            freelancers=frozenset(linked[order_id]),
        )
        for order_id, column, manager, quest_owner, staff in rows
    }


def _by_order(rows: Iterable[Any]) -> defaultdict[int, set[int]]:
    found: defaultdict[int, set[int]] = defaultdict(set)
    for order_id, user_id in rows:
        found[order_id].add(user_id)
    return found


def _names(column: str | None, manager: Any, quest_owner: str | None) -> frozenset[str]:
    """`build_mine_sql_filter` 가 견주는 칸의 이름들. 한 칸에 여럿을 적은 글은 나누지 않는다."""
    party = manager if isinstance(manager, dict) else {}
    listed = party.get("names")
    texts = [column, party.get("name"), quest_owner, *(listed if isinstance(listed, list) else [])]
    return frozenset(text.lower() for text in texts if isinstance(text, str) and text)


def _numbers(values: Any) -> set[int]:
    return {value for value in values if isinstance(value, int)} if isinstance(values, list) else set()
