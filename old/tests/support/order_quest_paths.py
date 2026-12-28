"""퀘스트 승인 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_quest"

_TABLE = AreaPaths("order_quest", {}, {
    "audit_quest": ("foms.api.quest:_audit_quest", f"{_NEW}.service.approve:audit_quest"),
    "lock_order_row": ("foms.api.quest:lock_order_row", f"{_NEW}.service.approve:lock_order_row"),
    # 아래는 주문 규칙(order_rules)의 새 자리다. 이 덩이의 새 코드가 바로 부르므로 이 덩이의 스위치를 따른다.
    "append_next_stage_quest": ("foms.services.orders.quest_transition_service:_append_next_stage_quest", "foms.areas.order_rules.service.quest_transition:_append_next_stage_quest"),
    "enqueue_side_effect": ("foms.services.orders.order_transition_service:enqueue_side_effect", "foms.areas.order_rules.service.transition:enqueue_side_effect"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
