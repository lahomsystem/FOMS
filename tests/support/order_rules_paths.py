"""주문 규칙 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_rules"

_TABLE = AreaPaths("order_rules", {}, {
    "append_next_stage_quest": ("foms.services.orders.quest_transition_service:_append_next_stage_quest", f"{_NEW}.service.quest_transition:_append_next_stage_quest"),
    "enqueue_side_effect": ("foms.services.orders.order_transition_service:enqueue_side_effect", f"{_NEW}.service.transition:enqueue_side_effect"),
    "transition_clock": ("foms.services.orders.order_transition_service:now_utc_naive", f"{_NEW}.service.transition:now_utc_naive"),
    "override_clock": ("foms.services.orders.stage_override:now_utc_naive", f"{_NEW}.service.stage_override:now_utc_naive"),
    "cs_transition_order": ("foms.services.orders.cs_complete_service:transition_order", f"{_NEW}.service.cs_complete:transition_order"),
    "close_logistics_on_complete": ("foms.services.orders.cs_complete_service:_close_logistics_on_complete", f"{_NEW}.service.cs_complete:close_logistics_on_complete"),
    "build_change_rows": ("foms.services.orders.order_field_change_writer:build_change_rows", f"{_NEW}.service.field_change_writer:build_change_rows"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
