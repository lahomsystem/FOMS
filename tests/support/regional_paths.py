"""지방 · 자가실측 주문판 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_BOARD = "foms.web.measurement.dashboard"
_SAVE = "foms.api.orders.regional"
_MISSING = "foms.services.orders.regional_missing_orders"
_NEW_STATUS = "foms.areas.regional.routes.status"
_NEW_MISSING = "foms.areas.regional.service.missing"

_CODE = {
    # 체크 칸과 메모 저장
    "REGIONAL_ALLOWED_FIELDS": (f"{_SAVE}:REGIONAL_ALLOWED_FIELDS", f"{_NEW_STATUS}:REGIONAL_ALLOWED_FIELDS"),
    "_coerce_checklist_bool": (f"{_SAVE}:_coerce_checklist_bool", f"{_NEW_STATUS}:_coerce_checklist_bool"),
    # 주문판에 빠진 지방 주문
    "MISSING_ORDERS_EDIT_RETURN_URL": (
        f"{_MISSING}:MISSING_ORDERS_EDIT_RETURN_URL", f"{_NEW_MISSING}:MISSING_ORDERS_EDIT_RETURN_URL"),
    "MISSING_ORDERS_URL": (f"{_MISSING}:MISSING_ORDERS_URL", f"{_NEW_MISSING}:MISSING_ORDERS_URL"),
    "find_missing_regional_orders": (
        f"{_MISSING}:find_missing_regional_orders", f"{_NEW_MISSING}:find_missing_regional_orders"),
    # 주문판
    "regional_dashboard": (f"{_BOARD}:regional_dashboard", "foms.areas.regional.routes.page:regional_dashboard"),
}

_PATCHES: dict[str, tuple[str, str]] = {}

_FILES = {
    # '보낼까요?' 창을 여닫는 스크립트.
    "SHARE_STATUS_SCRIPT": ("regional-share-status.js", "dist/regional.js"),
    # 그 창의 글과 단추를 적어 둔 원본.
    "SHARE_STATUS_SOURCE": ("static/js/measurement/regional-share-status.js", "frontend/regional/share-status.ts"),
    # 지방 · 자가실측 주문판을 여는 동안 도는 파일.
    "BOARD_SOURCES": (
        ("foms/web/measurement/dashboard.py",),
        (
            "foms/areas/regional/routes/page.py",
            "foms/areas/regional/service/boards.py",
            "foms/areas/regional/queries/orders.py",
        ),
    ),
}

_TABLE = AreaPaths("regional", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
