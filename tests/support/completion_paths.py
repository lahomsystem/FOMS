"""완료 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths

_API = "foms.api.cs.dashboard"
_AS_VISITS = "foms.services.cs.completion_as_visits"
_NEW_AS_VISITS = "foms.areas.completion.service.as_visits"
_CHOSUNG = "foms.services.cs.completion_chosung_scan"
_NEW_ROWS = "foms.areas.completion.service.rows"
_NEW_SEARCH = "foms.areas.completion.service.search"
_WEB = "foms.web.cs.completion_dashboard"

_CODE = {
    # 완료 목록 API
    "_COMPLETION_CHOSUNG_SCAN_LIMIT": (f"{_API}:_COMPLETION_CHOSUNG_SCAN_LIMIT", f"{_NEW_SEARCH}:CHOSUNG_SCAN_LIMIT"),
    "_COMPLETION_SEARCH_LIMIT": (f"{_API}:_COMPLETION_SEARCH_LIMIT", f"{_NEW_SEARCH}:SEARCH_LIMIT"),
    "_att_view_url": (f"{_API}:_att_view_url", f"{_NEW_ROWS}:photo_url"),
    "_completion_base_query": (f"{_API}:_completion_base_query", f"{_NEW_SEARCH}:completion_query"),
    "_completion_order_matches_query": (f"{_API}:_completion_order_matches_query", f"{_NEW_SEARCH}:order_matches"),
    "_load_chosung_matches": (f"{_API}:_load_chosung_matches", f"{_NEW_SEARCH}:load_chosung_matches"),
    "_load_completion_orders": (f"{_API}:_load_completion_orders", f"{_NEW_SEARCH}:load_completion_orders"),
    "SETTLEMENT_DEPARTMENTS": (f"{_API}:SETTLEMENT_DEPARTMENTS", "foms.areas.settlement.service.deductions:DEPARTMENT_CODES"),
    # 초성 검색
    "completion_order_matches_query": (f"{_CHOSUNG}:completion_order_matches_query", f"{_NEW_SEARCH}:order_matches"),
    "load_chosung_matches": (f"{_CHOSUNG}:load_chosung_matches", f"{_NEW_SEARCH}:load_chosung_matches"),
    # AS 방문 줄
    "VERDICT_TYPE": (f"{_AS_VISITS}:VERDICT_TYPE", f"{_NEW_AS_VISITS}:VERDICT_TYPE"),
    "_in_period": (f"{_AS_VISITS}:_in_period", f"{_NEW_AS_VISITS}:in_period"),
    "_loads": (f"{_AS_VISITS}:_loads", f"{_NEW_AS_VISITS}:parse_json"),
    "as_log_entries": (f"{_AS_VISITS}:as_log_entries", f"{_NEW_AS_VISITS}:as_log_entries"),
    "attach_photos": (f"{_AS_VISITS}:attach_photos", f"{_NEW_AS_VISITS}:attach_photos"),
    "build_visit_row": (f"{_AS_VISITS}:build_visit_row", f"{_NEW_AS_VISITS}:build_visit_row"),
    "can_see_visit": (f"{_AS_VISITS}:can_see_visit", f"{_NEW_AS_VISITS}:can_see_visit"),
    "feed": (f"{_AS_VISITS}:feed", f"{_NEW_AS_VISITS}:feed"),
    "load_as_visits": (f"{_AS_VISITS}:load_as_visits", f"{_NEW_AS_VISITS}:load_as_visits"),
    "visit_entries": (f"{_AS_VISITS}:visit_entries", f"{_NEW_AS_VISITS}:visit_entries"),
    # 날마다 한 일 · 본 시공 끝남 · 재시공
    "load_work_days": ("foms.services.cs.completion_work_days:load_work_days", "foms.areas.completion.service.work_days:load_work_days"),
    "main_done": ("foms.services.cs.completion_feed:main_done", "foms.areas.completion.service.feed:main_done"),
    "remake_days": ("foms.services.cs.completion_remake_days:remake_days", "foms.areas.completion.service.remake_days:remake_days"),
    # 완료 화면
    "SETTLEMENT_DEPARTMENT_OPTIONS": (f"{_WEB}:SETTLEMENT_DEPARTMENT_OPTIONS", "foms.areas.settlement.schemas:DEPARTMENTS"),
    "_cash_receipt_issued": (f"{_WEB}:_cash_receipt_issued", ""),
    "_cash_receipt_state": (f"{_WEB}:_cash_receipt_state", ""),
    "_completion_amounts_visible": (f"{_WEB}:_completion_amounts_visible", ""),
    "_completion_month_key": (f"{_WEB}:_completion_month_key", ""),
    "_completion_row": (f"{_WEB}:_completion_row", ""),
    "_completion_settlement_memo": (f"{_WEB}:_completion_settlement_memo", ""),
    "_format_krw": (f"{_WEB}:_format_krw", ""),
}

_PATCHES = {
    # 완료 API 는 모듈을 거쳐 load_as_visits 를 부르므로 그 모듈에서 바꾼다.
    "load_as_visits": (f"{_AS_VISITS}:load_as_visits", f"{_NEW_AS_VISITS}:load_as_visits"),
    "_COMPLETION_RECENT_LIMIT": (f"{_API}:_COMPLETION_RECENT_LIMIT", f"{_NEW_SEARCH}:RECENT_LIMIT"),
    "_COMPLETION_BROWSE_LIMIT": (f"{_API}:_COMPLETION_BROWSE_LIMIT", f"{_NEW_SEARCH}:BROWSE_LIMIT"),
}

_FILES = {
    # 완료 화면을 열 때 고르는 틀(온 화면 · 조각).
    "PAGE_TEMPLATE": ("cs/completion_dashboard.html", "completion/page.html"),
    "FRAGMENT_TEMPLATE": ("cs/partials/completion_dashboard_fragment.html", "completion/fragment.html"),
    # static 아래 경로. 화면에 싣는 차례대로 적는다.
    "SCRIPTS": (
        (
            "js/cs/completion-cards.js",
            "js/cs/completion-photo-groups.js",
            "js/cs/completion-as-visit.js",
            "js/cs/completion-day-rows.js",
            "js/cs/completion-desk.js",
            "js/cs/completion-viewer.js",
            "js/cs/completion-remake.js",
            "js/cs/completion-feed.js",
        ),
        (),
    ),
}

_TABLE = AreaPaths("completion", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def script_tags() -> str:
    """시험용 HTML 끝에 붙일 완료 화면의 script 태그를 준다."""
    return "".join(f'<script src="/static/{path}"></script>' for path in _TABLE.get("SCRIPTS"))


def script_body(url: str) -> bytes | None:
    """완료 화면 스크립트를 달라는 주소면 파일 내용을, 아니면 None 을 준다."""
    path = url.partition("/static/")[2].partition("?")[0]
    if path not in _TABLE.get("SCRIPTS"):
        return None
    return (ROOT / "static" / path).read_bytes()
