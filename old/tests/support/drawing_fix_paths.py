"""도면 고치기 구역 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_API = "foms.api.drawing.erp_orders_drawing_fix"
_NEW = "foms.areas.drawing_fix.service.fix"

_PATCHES = {
    "enqueue_push": (f"{_API}:enqueue_push_for_notification", f"{_NEW}:enqueue_push_for_notification"),
    "emit_to_users": (f"{_API}:emit_erp_notification_to_users", f"{_NEW}:emit_erp_notification_to_users"),
}

_TABLE = AreaPaths("drawing_fix", {}, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
