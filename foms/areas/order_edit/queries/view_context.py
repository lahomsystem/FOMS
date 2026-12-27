"""고치기 화면에 그릴 값을 모은다 — DB 를 읽는 곳."""

from __future__ import annotations

from typing import Any

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.order_create import CREATED_EVENT
from models import OrderEvent, User


def build_order_creator(db: Any, order_id: int) -> dict[str, str] | None:
    """주문을 처음 만든 사람(접수인)과 만든 때. 주문을 만들 때 남긴 이벤트에서 읽는다.

    이벤트를 남기기 전에 만든 옛 주문은 None 이다. 짐작해서 채우지 않는다.
    """
    row = (
        db.query(User.name, User.username, OrderEvent.created_at)
        .join(User, User.id == OrderEvent.created_by_user_id)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == CREATED_EVENT)
        .order_by(OrderEvent.id.asc())
        .first()
    )
    if row is None:
        return None
    name, username, created_at = row
    return {
        "name": (name or username or "").strip() or "이름 없음",
        "created_at": format_datetime_kst(created_at, "%Y-%m-%d %H:%M") if created_at else "",
    }
