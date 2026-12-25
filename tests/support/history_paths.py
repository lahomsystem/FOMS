"""과거 이력 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths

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

# 템플릿은 templates 아래, 스크립트와 CSS 는 static 아래 경로로 적는다. 새 스크립트와 CSS 는 만들기 전 원본을 가리킨다.
_FILES = {
    "PAGE_TEMPLATE": ("orders/history_dashboard.html", "history/page.html"),
    "FRAGMENT_TEMPLATE": ("orders/partials/history_dashboard_fragment.html", "history/fragment.html"),
    "BODY_TEMPLATE": ("orders/partials/history_dashboard_body.html", "history/body.html"),
    # 목록이 여러 파일로 갈린 새 화면에서도 목록 전체의 글을 볼 때 쓴다.
    "BODY_PARTS": (
        ("orders/partials/history_dashboard_body.html",),
        ("history/body.html", "history/pc.html", "history/table.html", "history/phone.html"),
    ),
    # PC 머리글과 찾는 칸이 든 템플릿
    "PC_HEAD_TEMPLATE": ("orders/partials/history_dashboard_body.html", "history/pc.html"),
    "DETAIL_TEMPLATE": ("orders/partials/history_detail_content.html", "history/row_detail.html"),
    "PHONE_FILTERS_TEMPLATE": ("orders/partials/history_mobile_filters.html", "history/phone_filters.html"),
    "TABLET_CSS": ("css/contexts/history/history-tablet.css", "../frontend/history/css/tablet.css"),
    # 목록 템플릿이 화면에 싣는 이름
    "LINKED_CSS": ("css/contexts/history/history-tablet.css", "dist/history.css"),
    "LINKED_SCRIPT": ("js/foms/history-mobile.js", "dist/history.js"),
    "PHONE_SEARCH_SCRIPT": ("js/foms/history-mobile.js", "../frontend/history/phone.ts"),
    # 글자를 살피는 시험이 읽는 서버 파일. 저장소 맨 위에서 본 경로다.
    "ROUTE_SOURCE": ("foms/web/orders/history.py", "foms/areas/history/routes/history.py"),
}

_TABLE = AreaPaths("history", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def body_text() -> str:
    """목록 템플릿의 글을 모두 이어 준다."""
    return "\n".join((ROOT / "templates" / part).read_text(encoding="utf-8") for part in _TABLE.get("BODY_PARTS"))


def opens_side_sheet() -> bool:
    """이력 줄을 누르면 태블릿 옆 창이 뜨는 화면인지. 새 화면에는 이 창이 없다."""
    return "history_tablet_sheet" in body_text()


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
