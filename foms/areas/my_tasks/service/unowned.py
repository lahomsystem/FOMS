"""누구의 '내 할 일'에도 안 나오는 주문. 관리자가 담당을 채울 수 있게 모아 준다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.queries.days import schedule_rows
from foms.areas.my_tasks.queries.documents import row_words
from foms.areas.my_tasks.queries.mine import MineOrder, unbuilt_orders
from foms.areas.my_tasks.queries.owners import OwnerMarks, active_users, owner_marks
from foms.areas.my_tasks.schemas import Unowned
from foms.areas.my_tasks.service.access import is_admin, shown_to
from foms.areas.my_tasks.service.days import last_day, next_day, order_days
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_permissions import ADMIN_EXTRA_MINE_MANAGER_NAME

__all__ = ["unowned"]


def unowned(db: Session | scoped_session, user: Any, today: datetime.date) -> list[Unowned]:
    """시공이 안 끝났는데 담당이 비었거나, 적힌 이름이 '내 할 일'을 보는 누구와도 안 맞는 주문.

    관리자에게만 준다. 시공일이 지난 것(최근 것부터) · 다가오는 것(가까운 것부터) · 미정 차례다.
    """
    if not is_admin(user):
        return []
    orders = unbuilt_orders(db)
    marks = owner_marks(db, [one.id for one in orders])
    names, staff, freelancers = _viewers(db)
    left = [
        one
        for one in orders
        if not _has_owner(marks[one.id], names, staff, freelancers)
    ]
    due = _due_days(db, left, today.isoformat())
    words = row_words(db, list(due))
    rows = [
        Unowned(id=order_id, name=words[order_id].name, manager=marks[order_id].written, due=day)
        for order_id, day in due.items()
    ]
    passed = [row for row in rows if row["due"] and row["due"] < today.isoformat()]
    coming = [row for row in rows if row["due"] >= today.isoformat()]
    undated = [row for row in rows if not row["due"]]
    return [
        *sorted(passed, key=lambda row: (row["due"], row["id"]), reverse=True),
        *sorted(coming, key=lambda row: (row["due"], row["id"])),
        *sorted(undated, key=lambda row: row["id"], reverse=True),
    ]


def _viewers(db: Session | scoped_session) -> tuple[set[str], set[int], set[int]]:
    """'내 할 일'을 보는 사람들의 (이름, 직원 번호, 프리랜서 번호). 프리랜서는 이름으로 찾지 않는다."""
    names, staff, freelancers = set(), set(), set()
    for person in active_users(db):
        if not shown_to(person):
            continue
        if is_list_freelancer(person):
            freelancers.add(person.id)
            continue
        staff.add(person.id)
        names |= {text.strip().lower() for text in (person.name, person.username) if text}
        if is_admin(person):
            names.add(ADMIN_EXTRA_MINE_MANAGER_NAME.lower())
    return names - {""}, staff, freelancers


def _has_owner(
    marks: OwnerMarks, names: set[str], staff: set[int], freelancers: set[int]
) -> bool:
    return bool(marks.names & names or marks.staff & staff or marks.freelancers & freelancers)


def _due_days(
    db: Session | scoped_session, orders: list[MineOrder], today: str
) -> dict[int, str]:
    """주문마다 다가오는 시공일. 없으면 마지막으로 지난 시공일이고, 그것도 없으면 빈 글이다.

    시공일 없이 AS 만 받고 끝난 주문은 챙길 것이 없어 뺀다.
    """
    rows = schedule_rows(db, [one.id for one in orders])
    found = {}
    for one in orders:
        days = order_days(one, rows.get(one.id, ()), None, (), today=today, remake=False).construction
        if days or one.as_open or not one.had_as:
            found[one.id] = next_day(days, today) or last_day(days, today)
    return found
