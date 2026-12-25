"""AS 도면 구역 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_NOTIFY = "foms.services.orders.as_drawing_notify"
_NEW_NOTIFY = "foms.areas.drawing_as.service.drawing_notify"
_FILES_API = "foms.api.drawing.as_drawing_files"

_CODE: dict[str, tuple[str, str]] = {}

_PATCHES = {
    "enqueue_push": (f"{_NOTIFY}:enqueue_push_for_notification", f"{_NEW_NOTIFY}:enqueue_push_for_notification"),
    "get_storage": (f"{_FILES_API}:get_storage", "foms.areas.drawing_as.service.drawing_files_steps:get_storage"),
    "MAX_FILE_BYTES": ("foms.services.orders.as_drawing_files:MAX_FILE_BYTES",
                       "foms.areas.drawing_as.service.drawing_files:MAX_FILE_BYTES"),
    "MAX_FILES_PER_UPLOAD": (f"{_FILES_API}:MAX_FILES_PER_UPLOAD",
                             "foms.areas.drawing_as.routes.drawing_files:MAX_FILES_PER_UPLOAD"),
}

_TABLE = AreaPaths("drawing_as", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
