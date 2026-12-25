"""도면 작업 목록 구역 시험이 부르는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.drawing"
_NEW = "foms.areas.drawing_workbench.service"
_ROWS = (f"{_OLD}.request_drawer_rows", f"{_NEW}.request_drawer_rows")

_CODE = {
    "request_drawer": (f"{_OLD}.request_drawer", f"{_NEW}.request_drawer"),
    "tablet_pc_same": (f"{_OLD}.tablet_pc_same", f"{_NEW}.tablet_pc_same"),
    **{name: (f"{_ROWS[0]}:{name}", f"{_ROWS[1]}:{name}")
       for name in ("PAIR_WINDOW_SECONDS", "build_items", "_open_url", "_sales_requests")},
}

_PATCHES: dict[str, tuple[str, str]] = {}

_TABLE = AreaPaths("drawing_workbench", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
