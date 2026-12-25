"""지도 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_SNAPSHOT = "foms.services.map_snapshot"
_MEASURE = "foms.api.measurement.map"
_SHIP = "foms.api.shipment.ship_map"
_AREA = "foms.areas.site_map"
_NEW_QUEUE = f"{_AREA}.service.geocode_queue"
_NEW_SHIP_PINS = f"{_AREA}.service.ship_pins"

_CODE = {
    # 지도에 올릴 주문을 찾는 조회와 응답 만들기
    "build_measurement_snapshot": (f"{_SNAPSHOT}:build_measurement_snapshot", f"{_AREA}.service.snapshot:build_measurement_snapshot"),
    "build_measurement_map_query": (f"{_SNAPSHOT}:build_measurement_map_query", f"{_AREA}.queries.measure_orders:build_measurement_map_query"),
    "build_as_incomplete_map_query": (f"{_SNAPSHOT}:build_as_incomplete_map_query", f"{_AREA}.queries.as_orders:build_as_incomplete_map_query"),
    # 지도 HTML 만들기
    "FOMSMapGenerator": ("foms.services.common.map_generator:FOMSMapGenerator", f"{_AREA}.service.map_page:FOMSMapGenerator"),
    # 좌표 없는 주문을 대기열에 다시 넣기
    "FAILED_GEOCODE_REQUEUE_INTERVAL": (f"{_MEASURE}:FAILED_GEOCODE_REQUEUE_INTERVAL", f"{_NEW_QUEUE}:FAILED_GEOCODE_REQUEUE_INTERVAL"),
    "_enqueue_missing_measurement_geocodes": (
        f"{_MEASURE}:_enqueue_missing_measurement_geocodes", f"{_NEW_QUEUE}:_enqueue_missing_measurement_geocodes"),
    "_should_requeue_geocode": (f"{_MEASURE}:_should_requeue_geocode", f"{_NEW_QUEUE}:_should_requeue_geocode"),
    # 출고 지도
    "AS_PIN": (f"{_SHIP}:AS_PIN", f"{_NEW_SHIP_PINS}:AS_PIN"),
    "SHIP_PIN": (f"{_SHIP}:SHIP_PIN", f"{_NEW_SHIP_PINS}:SHIP_PIN"),
    "decorate_ship_items": (f"{_SHIP}:decorate_ship_items", f"{_NEW_SHIP_PINS}:decorate_ship_items"),
    "parse_ship_marks": (f"{_SHIP}:parse_ship_marks", f"{_AREA}.schemas.ship_marks:parse_ship_marks"),
}

_PATCHES = {
    "enqueue_geocode_order_address": (f"{_MEASURE}:enqueue_geocode_order_address", f"{_NEW_QUEUE}:enqueue_geocode_order_address"),
    "now_utc_naive": (f"{_MEASURE}:now_utc_naive", f"{_NEW_QUEUE}:now_utc_naive"),
}

_TABLE = AreaPaths("site_map", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
