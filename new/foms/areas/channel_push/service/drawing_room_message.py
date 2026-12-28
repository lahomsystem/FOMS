"""도면방에 보낼 글을 짓는다."""

from __future__ import annotations

from typing import Any

__all__ = ["build_drawing_room_push_text"]


def build_drawing_room_push_text(order: Any) -> str:
    """도면방 PUSH 본문을 조립한다 — 고객 이름 한 줄.

    Args:
        order: 대상 주문.

    Returns:
        고객 이름. 이름이 비어 있으면 ``주문 #<id>``, 그것도 못 만들면 빈 문자열.
    """
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    order_id = getattr(order, "id", None)
    return f"주문 #{order_id}" if order_id else ""
