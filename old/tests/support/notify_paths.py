"""뒤에서 도는 알림 시험이 부르는 이름이 옛 코드와 새 코드 어디에 있는지 적은 표."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE: dict[str, tuple[str, str]] = {
    "send_push_for_notification": ("foms.services.notifications.push_sender:send_push_for_notification", "foms.areas.notify.service.push_send:send_push_for_notification"),
    "enqueue_push_for_notification": ("foms.services.notifications.push_sender:enqueue_push_for_notification", "foms.areas.notify.service.push_queue:enqueue_push_for_notification"),
    "QUEUED_PUSH_STALE_AFTER": ("foms.services.notifications.push_sender:QUEUED_PUSH_STALE_AFTER", "foms.areas.notify.schemas.push_rules:QUEUED_PUSH_STALE_AFTER"),
    "escalate_overdue_urgent": ("foms.services.notifications.escalation:escalate_overdue_urgent", "foms.areas.notify.service.escalation:escalate_overdue_urgent"),
    "handle_notification_push": ("foms.services.notifications.notification_push_delivery:handle_notification_push", "foms.areas.notify.service.push_outbox:handle_notification_push"),
}

#: 가짜는 만든 파일이 아니라 그 이름을 읽어 쓰는 파일에 끼운다.
_PATCHES: dict[str, tuple[str, str]] = {
    "_import_pywebpush": (
        "foms.services.notifications.push_sender:_import_pywebpush",
        "foms.areas.notify.service.push_send:_import_pywebpush",
    ),
}

_TABLE = AreaPaths("notify", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
