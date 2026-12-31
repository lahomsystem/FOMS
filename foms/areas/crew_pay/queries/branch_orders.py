"""지사가 실측했을 만한 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import selectinload

from models import Order, OrderScheduleDate


def branch_order_query(db: Any, labels: Iterable[str], first: str, last: str, extra_ids: Iterable[int] = ()) -> Any:
    """그 사이에 실측일이 있고 담당자 칸에 지사 이름이 든 주문(자가 실측 · 초안 뺌) 또는 고친 기록이 붙은 주문.

    담당자는 여기서 넓게 고르고 :func:`is_branch_order` 가 대표 한 명으로 다시 가른다. 휴지통 주문도 읽는다 —
    다녀온 뒤에 지운 집은 실측비를 준다.
    """
    dated = db.query(OrderScheduleDate.order_id).filter(OrderScheduleDate.kind == "measurement",
                                                        OrderScheduleDate.date >= first, OrderScheduleDate.date <= last)
    cells = [func.lower(func.replace(func.coalesce(cell, ""), " ", ""))
             for cell in (Order.manager_name, Order.structured_data["parties"]["manager"]["name"].as_string())]
    named = or_(*[cell.contains(label, autoescape=True) for cell in cells for label in sorted(set(labels)) if label])
    return (db.query(Order).options(selectinload(Order.schedule_dates))
            .filter(Order.active_including_trashed_filter(),
                    or_(and_(Order.id.in_(dated), Order.is_self_measurement.isnot(True), named),
                        Order.id.in_(sorted(set(extra_ids)) or [-1])))
            .order_by(Order.id))
