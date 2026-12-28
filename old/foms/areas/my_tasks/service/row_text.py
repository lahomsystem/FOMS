"""줄에 적을 품목 글과 AS 접수 글."""

from __future__ import annotations

from foms.areas.my_tasks.service.gather import Gathered
from foms.services.orders.as_content_text import as_reception_text
from foms.services.orders.glance_rules import items_label

__all__ = ["as_text", "items_text"]

_AS_TEXT_LENGTH = 60


def items_text(got: Gathered, order_id: int) -> str:
    """'붙박이장 외 1'. 품목 칸이 목록이 아닌 옛 주문은 빈 글이다."""
    items = got.words[order_id].items
    return items_label({"items": items if isinstance(items, list) else []})


def as_text(got: Gathered, order_id: int) -> str:
    """AS 접수 내용의 첫 줄. 적힌 것이 없으면 품목을 적는다."""
    lines = as_reception_text(got.orders[order_id].structured_data).splitlines()
    first = next((line.strip() for line in lines if line.strip()), "")
    return first[:_AS_TEXT_LENGTH].rstrip() or items_text(got, order_id)
