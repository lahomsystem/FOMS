"""도면 주고받기 구역 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_TRANSFER = "foms.api.drawing.erp_orders_drawing"
_DRAFTSMAN = "foms.api.drawing.erp_orders_draftsman"
_REVISION = "foms.api.drawing.erp_orders_revision"
_NEW = "foms.areas.drawing_handoff"

_CODE = {
    "perform_drawing_transfer": (f"{_TRANSFER}:perform_drawing_transfer", f"{_NEW}.service.transfer:perform_drawing_transfer"),
    "notify_remake_to_factory": (f"{_TRANSFER}:_notify_remake_to_factory",
                                 f"{_NEW}.service.transfer_hotfix:_notify_remake_to_factory"),
}

_PATCHES = {
    "transfer_emit": (f"{_TRANSFER}:emit_erp_notification_to_users", f"{_NEW}.service.transfer_after:emit_erp_notification_to_users"),
    "transfer_now": (f"{_TRANSFER}:now_utc_naive", f"{_NEW}.service.transfer_check:now_utc_naive"),
    "transfer_lock_order_row": (f"{_TRANSFER}:lock_order_row", f"{_NEW}.routes.transfer:lock_order_row"),
    "transfer_list_thumbs": (f"{_TRANSFER}:schedule_list_thumbs", f"{_NEW}.service.transfer_after:schedule_list_thumbs"),
    "upload_get_storage": (f"{_TRANSFER}:get_storage", f"{_NEW}.routes.transfer:get_storage"),
    "cancel_emit": (f"{_TRANSFER}:emit_erp_notification_to_users",
                    f"{_NEW}.service.cancel_transfer_save:emit_erp_notification_to_users"),
    "cancel_now": (f"{_TRANSFER}:now_utc_naive", f"{_NEW}.queries.cancel_transfer:now_utc_naive"),
    "cancel_lock_order_row": (f"{_TRANSFER}:lock_order_row", f"{_NEW}.routes.cancel_transfer:lock_order_row"),
    "check_lock_order_row": (f"{_REVISION}:lock_order_row", f"{_NEW}.queries.revision_check:lock_order_row"),
    "check_now": (f"{_REVISION}:now_utc_naive", f"{_NEW}.service.revision_check:now_utc_naive"),
    "draftsman_audit": (f"{_DRAFTSMAN}:_audit_draftsman_assign", f"{_NEW}.service.draftsman:_audit_draftsman_assign"),
    "draftsman_apply": (f"{_DRAFTSMAN}:apply_drawing_assignees", f"{_NEW}.service.draftsman:apply_drawing_assignees"),
}

_TABLE = AreaPaths("drawing_handoff", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
