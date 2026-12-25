"""과거 이력 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_READ = "foms.services.history_read_model"
_NEW_READ = "foms.areas.history.queries.history"
_WEB = "foms.web.orders.history"
_NEW_ROUTES = "foms.areas.history.routes.history"

_CODE = {
    "compute_history_page_blob": (f"{_READ}:compute_history_page_blob", f"{_NEW_READ}:compute_history_page_blob"),
    "paginate_history_order_ids": (f"{_READ}:paginate_history_order_ids", f"{_NEW_READ}:paginate_history_order_ids"),
    # 화면 조각의 판 번호를 만드는 모듈
    "FRAGMENT_VERSION": (_WEB, _NEW_ROUTES),
}

_PATCHES = {
    "get_or_compute_dashboard_slice": (
        f"{_WEB}:get_or_compute_dashboard_slice", "foms.areas.history.service.history:get_or_compute_dashboard_slice"),
}

_TABLE = AreaPaths("history", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
