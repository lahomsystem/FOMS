"""주문 단계 할 일 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_quest.routes import api

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "quest.api_order_quest_get": api.api_order_quest_get,
    "quest.api_order_quest_create": api.api_order_quest_create,
    "quest.api_order_quest_approve": api.api_order_quest_approve,
    "quest.api_order_quest_update_status": api.api_order_quest_update_status,
}
