"""도면 확정 구역 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_REVISION = "foms.api.drawing.erp_orders_revision"
_NEW_NOTIFY = "foms.areas.drawing_confirm.service.revision_notify"

_CODE: dict[str, tuple[str, str]] = {}

_PATCHES = {
    "revision_emit": (f"{_REVISION}:emit_erp_notification_to_users", f"{_NEW_NOTIFY}:emit_erp_notification_to_users"),
    "revision_enqueue_push": ("foms.services.notifications.push_sender:enqueue_push_for_notification",
                              f"{_NEW_NOTIFY}:enqueue_push_for_notification"),
    "revision_now": (f"{_REVISION}:now_utc_naive", "foms.areas.drawing_confirm.service.revision:now_utc_naive"),
    "revision_lock_order_row": (f"{_REVISION}:lock_order_row", "foms.areas.drawing_confirm.queries.revision:lock_order_row"),
}

_TABLE = AreaPaths("drawing_confirm", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
