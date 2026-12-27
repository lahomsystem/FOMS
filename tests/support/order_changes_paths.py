"""바뀐 내역 시험이 찾는 화면 파일마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_OLD_HISTORY, _NEW_HISTORY = "js/orders/order-change-history.js", "dist/order-changes.js"

#: 바뀐 내역 묶음은 새 주문 고치기 화면만 부른다. 옛 주문 고치기 화면은 바뀐 내역의 스위치와 상관없이 옛 파일을 부른다.
_CHANGES = AreaPaths("order_changes", {}, {}, {"HISTORY_JS": (_OLD_HISTORY, _NEW_HISTORY)})
_EDIT_SCREEN = AreaPaths("order_edit", {}, {}, {"HISTORY_JS": (_OLD_HISTORY, _CHANGES.get("HISTORY_JS"))})


def __getattr__(name: str) -> Any:
    return _EDIT_SCREEN.get(name)
