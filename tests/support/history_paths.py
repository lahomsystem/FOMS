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

# 템플릿은 templates 아래, 스크립트와 CSS 는 static 아래 경로로 적는다. 새 이름이 정해지면 뒤 칸을 채운다.
_FILES = {
    "PAGE_TEMPLATE": ("orders/history_dashboard.html", ""),
    "FRAGMENT_TEMPLATE": ("orders/partials/history_dashboard_fragment.html", ""),
    "BODY_TEMPLATE": ("orders/partials/history_dashboard_body.html", ""),
    "DETAIL_TEMPLATE": ("orders/partials/history_detail_content.html", ""),
    "PHONE_FILTERS_TEMPLATE": ("orders/partials/history_mobile_filters.html", ""),
    "TABLET_CSS": ("css/contexts/history/history-tablet.css", ""),
    "PHONE_SEARCH_SCRIPT": ("js/foms/history-mobile.js", ""),
    # 글자를 살피는 시험이 읽는 서버 파일. 저장소 맨 위에서 본 경로다.
    "ROUTE_SOURCE": ("foms/web/orders/history.py", "foms/areas/history/routes/history.py"),
}

_TABLE = AreaPaths("history", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
