"""휴무 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    "DayoffError": ("foms.services.installer_dayoff:DayoffError", "foms.areas.dayoff.service.requests:DayoffError"),
    "approve_request": (
        "foms.services.installer_dayoff:approve_request",
        "foms.areas.dayoff.service.requests:approve_request",
    ),
    "parse_dates": ("foms.services.installer_dayoff:parse_dates", "foms.areas.dayoff.service.requests:parse_dates"),
    "reject_request": (
        "foms.services.installer_dayoff:reject_request",
        "foms.areas.dayoff.service.requests:reject_request",
    ),
}

#: 바꿔치기할 때는 이름을 만든 모듈이 아니라 읽어 쓰는 모듈을 적는다.
_PATCHES: dict[str, tuple[str, str]] = {}

_FILES = {
    "SHEET_SCRIPT": ("js/construction/dayoff-sheet.js", "dist/dayoff-worker.js"),
    "MINE_SCRIPT": ("js/construction/dayoff-mine.js", "dist/dayoff-worker.js"),
    "WORKER_CSS": ("css/components/foms-dayoff.css", "dist/dayoff-worker.css"),
}

_TABLE = AreaPaths("dayoff", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
