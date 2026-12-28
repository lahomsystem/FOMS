"""가까운 주문 찾기 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_lookup"

_TABLE = AreaPaths("order_lookup", {}, {
    "resolve_nearby_start_coordinates": ("foms.api.orders.nearby:resolve_nearby_start_coordinates", f"{_NEW}.service.nearby:resolve_nearby_start_coordinates"),
    "compute_nearby_success_payload": ("foms.api.orders.nearby:compute_nearby_success_payload", f"{_NEW}.service.nearby:compute_nearby_success_payload"),
    "compute_construction_nearby_success_payload": ("foms.api.orders.nearby:compute_construction_nearby_success_payload", f"{_NEW}.service.nearby:compute_construction_nearby_success_payload"),
    "load_measurement_nearby_valid_items": ("foms.api.orders.nearby:load_measurement_nearby_valid_items", f"{_NEW}.service.nearby:load_measurement_nearby_valid_items"),
    "load_construction_nearby_valid_items": ("foms.api.orders.nearby:load_construction_nearby_valid_items", f"{_NEW}.service.nearby:load_construction_nearby_valid_items"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
