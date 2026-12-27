"""주문 목록의 시험이 바꿔 끼우는 모듈마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_list.service"

_TABLE = AreaPaths("order_list", {
    "copy": ("foms.services.order_copy", f"{_NEW}.copy"),
    "copy_request": ("foms.api.orders.copy", f"{_NEW}.copy_request"),
}, {}, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
