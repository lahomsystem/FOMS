"""통합 검색 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.foms_unified_search"
_NEW = "foms.areas.search"
_CANDIDATES = f"{_NEW}.service.candidates"
_HITS = f"{_NEW}.service.hits"
_MATCH = f"{_NEW}.service.match"
_QUERIES = f"{_NEW}.queries.orders"

_CODE = {
    "_base_orders_query": (f"{_OLD}:_base_orders_query", f"{_CANDIDATES}:_base_orders_query"),
    "_collect_search_hits": (f"{_OLD}:_collect_search_hits", f"{_HITS}:_collect_search_hits"),
    "_history_style_orders_query": (f"{_OLD}:_history_style_orders_query", f"{_CANDIDATES}:_history_style_orders_query"),
    "_order_extra_text_fields": (f"{_OLD}:_order_extra_text_fields", f"{_MATCH}:_order_extra_text_fields"),
    "_order_id_prefilter": (f"{_OLD}:_order_id_prefilter", f"{_QUERIES}:_order_id_prefilter"),
    "_owner_scope": (f"{_OLD}:_owner_scope", f"{_QUERIES}:_owner_scope"),
    "_relevance_rank": (f"{_OLD}:_relevance_rank", f"{_HITS}:_relevance_rank"),
    "construction_scope_user": (f"{_OLD}:construction_scope_user", f"{_QUERIES}:construction_scope_user"),
    "is_chosung_query": (f"{_OLD}:is_chosung_query", f"{_NEW}.schemas.terms:is_chosung_query"),
    "matches_query": (f"{_OLD}:matches_query", f"{_MATCH}:matches_query"),
    "search_unified": (f"{_OLD}:search_unified", f"{_HITS}:search_unified"),
    # '내 주문만' 조건을 만드는 모듈
    "OWNER_SCOPE_MODULE": (_OLD, _QUERIES),
}

_PATCHES = {
    "_MAX_HISTORY_FALLBACK_ROWS": (f"{_OLD}:_MAX_HISTORY_FALLBACK_ROWS", f"{_CANDIDATES}:_MAX_HISTORY_FALLBACK_ROWS"),
    "_MAX_SQL_ROWS": (f"{_OLD}:_MAX_SQL_ROWS", f"{_HITS}:_MAX_SQL_ROWS"),
    # 번호와 전화로 먼저 추리는 쪽의 줄 수 한도. 옛 코드에서는 _MAX_SQL_ROWS 와 같은 자리다.
    "_MAX_SQL_ROWS_in_prefilter": (f"{_OLD}:_MAX_SQL_ROWS", f"{_QUERIES}:_MAX_SQL_ROWS"),
    "_history_style_orders_query": (f"{_OLD}:_history_style_orders_query", f"{_HITS}:_history_style_orders_query"),
}

# 템플릿은 templates 아래, 스크립트와 CSS 는 static 아래 경로로 적는다.
_FILES = {
    "OVERLAY_TEMPLATE": ("partials/shared/foms_search_overlay.html", "search/overlay.html"),
    "RESULTS_TEMPLATE": ("partials/shared/foms_search_results_partial.html", "search/results.html"),
    "OVERLAY_SCRIPT_LINK": ("js/foms/search.js", "dist/search.js"),
    "OVERLAY_SCRIPT": ("js/foms/search.js", "../frontend/search/overlay.ts"),
    "OVERLAY_CSS_LINK": ("css/components/foms-search-overlay.css", "dist/search.css"),
    "OVERLAY_CSS": ("css/components/foms-search-overlay.css", "../frontend/search/css/overlay.css"),
}

_TABLE = AreaPaths("search", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
