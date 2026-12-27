"""현황판에서 찾은 글을 과거 이력으로 이어 주는 링크."""

from __future__ import annotations

from typing import Any

from flask import request, url_for

from foms.areas.board.queries.orders import count_orders_off_board
from foms.services.common.partner_order_filter import (
    partner_filter_args,
    partner_filter_value,
)
from foms.services.foms_unified_search import is_chosung_query


def _history_more_link(db: Any, words: str) -> dict[str, Any] | None:
    """현황판에 나오지 않는 주문이 더 있으면 그 수와 과거 이력 주소를 준다. 첫소리로 찾을 때는 세지 않는다."""
    if is_chosung_query(words):
        return None
    count = count_orders_off_board(db, words, partner_filter_value(request))
    if count <= 0:
        return None
    args = {"q": words, "from_dashboard": "1", **partner_filter_args(request)}
    return {"count": count, "href": url_for("erp_history.history_dashboard", **args)}
