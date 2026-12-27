"""퀘스트 승인 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_quest"

_TABLE = AreaPaths("order_quest", {}, {
    "audit_quest": ("foms.api.quest:_audit_quest", f"{_NEW}.service.approve:audit_quest"),
    "lock_order_row": ("foms.api.quest:lock_order_row", f"{_NEW}.service.approve:lock_order_row"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
