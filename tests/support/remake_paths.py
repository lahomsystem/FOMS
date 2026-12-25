"""재제작 구역 시험이 바꿔치기하는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType

from tests.support.area_paths import AreaPaths

_PATCHES = {
    "notify_installer_assigned": ("foms.api.remake:notify_installer_assigned",
                                  "foms.areas.remake.routes.remake:notify_installer_assigned"),
    "send_drawing_room_message": ("foms.services.notifications.remake_notice:send_drawing_room_message",
                                  "foms.areas.remake.service.remake_notice:send_drawing_room_message"),
}

_TABLE = AreaPaths("remake", {}, _PATCHES, {})


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
