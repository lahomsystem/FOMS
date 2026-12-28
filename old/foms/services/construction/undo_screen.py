"""시공 탭 화면에 취소 단추를 단다(설계서 2026-12-22-construction-undo).

규칙은 :mod:`foms.services.construction.undo` 의 :func:`undo_view` 가 정하고, 여기서는 화면 줄에 그 값을 옮기기만 한다.
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.construction.undo import undo_view
from foms.services.datetime_kst import to_utc_naive
from models import Order, OrderEvent

#: 오늘 시공 불가로 넘긴 집을 첫 화면에 다시 보여 주는 최대 수.
FAILED_LIMIT = 10
_KST = datetime.timezone(datetime.timedelta(hours=9))


def attach_undo(rows: Iterable[dict], orders: Iterable[Any], user: Any, today: datetime.date) -> None:
    """화면 줄(``id`` 를 가진 dict)마다 ``undo`` 를 단다 — ``{id, action, label}`` 또는 None. 쿼리 없음."""
    by_id = {order.id: order for order in orders}
    for row in rows:
        order = by_id.get(row.get("id"))
        row["undo"] = undo_view(order, user, today) if order is not None else None


def failed_today(db: Any, user: Any, today: datetime.date, shown_ids: Iterable[int]) -> list[dict]:
    """이 사람이 오늘 [시공 불가]를 눌러 오늘 목록에서 빠진 집 — 폰 첫 화면에서 취소할 수 있게(쿼리 1번).

    날을 다시 잡으면 카드가 새 날로 옮겨 가서 잘못 누른 줄 알아도 찾을 수 없다.
    """
    if user is None:
        return []
    start = to_utc_naive(datetime.datetime.combine(today, datetime.time.min, tzinfo=_KST))
    pressed = (db.query(OrderEvent.order_id)
               .filter(OrderEvent.event_type == "CONSTRUCTION_REWORKED",
                       OrderEvent.created_by_user_id == user.id, OrderEvent.created_at >= start))
    query = db.query(Order).filter(Order.active_filter(), Order.id.in_(pressed))
    shown = list(shown_ids)
    if shown:
        query = query.filter(Order.id.notin_(shown))
    found = []
    for order in query.order_by(Order.id.asc()).limit(FAILED_LIMIT).all():
        undo = undo_view(order, user, today)
        if undo and undo["action"] == "fail":
            customer = ((order.structured_data or {}).get("parties") or {}).get("customer") or {}
            found.append({"id": order.id, "customer": customer.get("name") or order.customer_name or "", "undo": undo})
    return found
