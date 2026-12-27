"""주문 변경 이력 탭 시험이 찾는 파일 이름을 옛 자리와 새 자리로 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_TABLE = AreaPaths("order_changes", {}, {}, {
    "HISTORY_JS": ("js/orders/order-change-history.js", "dist/order-changes.js"),
})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
