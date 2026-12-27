"""주문 칸 하나 고치기 시험이 부르고 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_field"

_TABLE = AreaPaths("order_field", {
    "field_constants": ("foms.api.orders.field_update", f"{_NEW}.service.field_values"),
}, {
    "asrec_invalidate": ("foms.services.shipment_as_recommendation_cache:invalidate_shipment_as_recommendation_cache",
                         f"{_NEW}.service.field_effects:invalidate_shipment_as_recommendation_cache"),
    "log_access": ("foms.api.orders.field_update:log_access", f"{_NEW}.service.field_record:log_access"),
    "record_field_changes": ("foms.api.orders.field_update:record_field_changes", f"{_NEW}.service.field_record:record_field_changes"),
    "sync_erp_flat_columns": ("foms.api.orders.field_update:sync_erp_flat_columns", f"{_NEW}.service.field_update:sync_erp_flat_columns"),
    "apply_production_change_alert": ("foms.services.notifications.production_change:apply_production_change_alert", f"{_NEW}.service.field_effects:apply_production_change_alert"),
    "status_clock": ("foms.api.orders.field_update:now_utc_naive", f"{_NEW}.service.field_status:now_utc_naive"),
    "writer_clock": ("foms.api.orders.field_update:now_utc_naive", f"{_NEW}.service.field_writers:now_utc_naive"),
    # 아래는 주문 규칙(order_rules)의 새 자리다. 이 덩이의 새 코드가 바로 부르므로 이 덩이의 스위치를 따른다.
    "transition_clock": ("foms.services.orders.order_transition_service:now_utc_naive", "foms.areas.order_rules.service.transition:now_utc_naive"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
