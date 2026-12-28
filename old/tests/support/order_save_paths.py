"""주문 저장 시험이 부르고 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_save"

_TABLE = AreaPaths("order_save", {
    "patch_fields_source": ("foms.api.erp_orders_structured:api_patch_order_structured_fields", f"{_NEW}.service.patch_fields"),
    "create_session_draft": ("foms.api.erp_orders_structured:_create_session_draft", f"{_NEW}.service.draft_session:_create_session_draft"),
    "force_preserve_server_state": ("foms.api.erp_orders_structured:_force_preserve_as_server_state", f"{_NEW}.service.preserve:_force_preserve_as_server_state"),
    "shipment_server_owned_keys": ("foms.api.erp_orders_structured:_SHIPMENT_SERVER_OWNED_KEYS", f"{_NEW}.service.preserve:_SHIPMENT_SERVER_OWNED_KEYS"),
}, {
    "payment_clock": ("foms.api.erp_orders_structured:now_utc_naive", f"{_NEW}.service.payment_confirm:now_utc_naive"),
    "draft_clock": ("foms.api.erp_orders_structured:now_utc_naive", f"{_NEW}.service.draft_session:now_utc_naive"),
    "lock_order_row": ("foms.api.erp_orders_structured:lock_order_row", f"{_NEW}.service.patch_fields:lock_order_row"),
    "lock_draft_token": ("foms.api.erp_orders_structured:_lock_draft_token_if_supported", f"{_NEW}.service.draft_session:lock_draft_token_if_supported"),
    "record_structured_events": ("foms.api.erp_orders_structured:_record_structured_events", f"{_NEW}.service.put_save:record_structured_events"),
    "apply_structured_side_effects": ("foms.api.erp_orders_structured:_apply_structured_side_effects", f"{_NEW}.service.put_save:apply_structured_side_effects"),
    "finalize_draft_state": ("foms.api.erp_orders_structured:_finalize_draft_state", f"{_NEW}.service.put_save:finalize_draft_state"),
    "shipment_server_owned_keys": ("foms.api.erp_orders_structured:_SHIPMENT_SERVER_OWNED_KEYS", f"{_NEW}.service.preserve:_SHIPMENT_SERVER_OWNED_KEYS"),
    "is_split": ("foms.api.erp_orders_structured:is_split", f"{_NEW}.service.preserve:is_split"),
    # 아래는 주문 규칙(order_rules)의 새 자리다. 이 덩이의 새 코드가 바로 부르므로 이 덩이의 스위치를 따른다.
    "build_change_rows": ("foms.services.orders.order_field_change_writer:build_change_rows", "foms.areas.order_rules.service.field_change_writer:build_change_rows"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
