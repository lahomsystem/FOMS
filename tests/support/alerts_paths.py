"""알림 종과 급한 알림 시험이 부르는 이름이 옛 코드와 새 코드 어디에 있는지 적은 표."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE: dict[str, tuple[str, str]] = {}

#: 가짜는 만든 파일이 아니라 그 이름을 읽어 쓰는 파일에 끼운다.
_PATCHES: dict[str, tuple[str, str]] = {
    "enqueue_side_effect": (
        "foms.api.notifications:enqueue_side_effect",
        "foms.areas.alerts.service.urgent:enqueue_side_effect",
    ),
    "urgent_emit": (
        "foms.services.notifications.realtime_notifications:emit_erp_notification_to_users",
        "foms.areas.alerts.service.urgent:emit_erp_notification_to_users",
    ),
    "send_emit": (
        "foms.services.notifications.realtime_notifications:emit_erp_notification_to_users",
        "foms.areas.alerts.service.send:emit_erp_notification_to_users",
    ),
    "send_push": (
        "foms.services.notifications.push_sender:enqueue_push_for_notification",
        "foms.areas.alerts.service.send:enqueue_push_for_notification",
    ),
}

#: 화면이 싣는 스크립트 · CSS. dist 파일은 빌드 전이면 주소에 판 번호가 없어, 시험은 이름만 본다.
_FILES: dict[str, tuple[str, str]] = {
    "urgent_style": ("css/components/foms-urgent-alert.css", "dist/alerts-urgent.css"),
    "write_script": ("js/foms/notification-write.js", "dist/alerts-write.js"),
    "sound_script": ("js/foms/urgent-sound.js", "dist/alerts-urgent.js"),
    "urgent_script": ("js/foms/foms-urgent-alert.js", "dist/alerts-urgent.js"),
    "panel_script": ("js/foms/mobile-notification.js", "dist/alerts-panel.js"),
    "sync_script": ("js/foms/foms-alert-sync.js", "dist/alerts-sync.js"),
}

_TABLE = AreaPaths("alerts", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
