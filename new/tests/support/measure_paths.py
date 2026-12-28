"""실측 현황 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import inspect
import os
from types import ModuleType
from typing import Any

from tests.support.area_paths import AREAS_ENV, AreaPaths

_API = "foms.api.measurement.routes"
_CHECK = "foms.services.measurement.visit_check"
_COLOR = "foms.services.measurement.manager_color"
_COLORS = "foms.services.measurement_manager_colors"
_CTA = "foms.services.measurement.drawing_transfer_cta"
_DATES = "foms.services.measurement_dates"
_FILTERS = "foms.services.measurement_dashboard_filters"
_MODEL = "foms.services.measurement_read_model"
_TIME = "foms.services.measurement_time"
_UNDATED = "foms.services.measurement_undated"
_VISIT = "foms.api.orders.measurement_visit"
_WEB = "foms.web.measurement.dashboard"
_NEW = "foms.areas.measure"


def _same(old: str, new: str, *names: str) -> dict[str, tuple[str, str]]:
    """이름은 그대로이고 모듈만 바뀐 것들."""
    return {name: (f"{old}:{name}", f"{_NEW}.{new}:{name}") for name in names}


_CODE = {
    **_same(_FILTERS, "schemas.filters", "MeasurementDashboardFilters", "parse_measurement_dashboard_filters"),
    **_same(_TIME, "schemas.visit_time", "parse_measurement_time_minutes", "measurement_glance_time_key"),
    **_same(_DATES, "schemas.dates", "extract_all_measurement_dates"),
    **_same(
        _API, "schemas.region",
        "annotate_measurement_case_groups", "measurement_case_sort_key", "measurement_region_key", "normalize_address_for_sort",
        "measurement_sido_rank", "_measurement_sigungu_token", "MEASUREMENT_SIGUNGU_SUFFIXES", "MEASUREMENT_SIDO_NAMES",
        "MEASUREMENT_SIDO_ORDER", "MEASUREMENT_SIGUNGU_TO_SIDO", "MEASUREMENT_SIGUNGU_ALIASES",
    ),
    **_same(
        _CHECK, "schemas.visit_marks",
        "MEASUREMENT_VISITS_CAP", "MEASUREMENT_VISITS_KEY", "apply_visit_mark", "is_visit_marked", "normalize_visit_date",
        "visit_entry",
    ),
    **_same(_CHECK, "service.glance", "build_measurement_glance_groups"),
    **_same("foms.services.measurement.site_memo", "service.glance", "build_site_memo"),
    **_same(_COLOR, "schemas.color_slots", "MANAGER_COLOR_SLOT_COUNT", "build_manager_color_slots", "manager_color_slot"),
    **_same(_COLOR, "queries.people", "load_manager_color_slots"),
    **_same("foms.services.measurement.same_day_mark", "queries.people", "load_same_day_marks"),
    **_same(
        _COLORS, "service.manager_colors",
        "DEFAULT_MEASUREMENT_MANAGER_BG_COLOR", "MEASUREMENT_MANAGER_PALETTE", "build_measurement_manager_color_map",
        "resolve_measurement_manager_color",
    ),
    **_same(_CTA, "service.drawing_transfer_cta", "DRAWING_TRANSFER_LABEL", "TEAM_MODE_BLOCKED_REASON"),
    **_same(
        _MODEL, "queries.scope",
        "MEASUREMENT_MAIN_SEED_LIMIT", "fetch_measurement_main_seed_rows", "_build_measurement_raw_match_filter",
    ),
    **_same(_MODEL, "service.main_rows", "compute_measurement_main_rows_blob"),
    **_same(
        _UNDATED, "queries.undated",
        "MEASUREMENT_UNDATED_DISPLAY_CAP", "MEASUREMENT_UNDATED_SCAN_LIMIT", "apply_measurement_undated_sql_scope",
    ),
    **_same(
        _UNDATED, "service.undated",
        "build_measurement_undated_payload", "is_measurement_undated", "resolve_manager_name",
    ),
    **_same(_API, "service.field_update", "MEASUREMENT_UPDATE_FIELDS"),
    **_same(_WEB, "service.delivery", "MEASUREMENT_SALES_DELIVERY_CAP"),
}

_PATCHES = {
    # 화면 · 요약 주소가 읽는 오늘.
    "page_today": (f"{_WEB}:get_today_kst", f"{_NEW}.routes.page:get_today_kst"),
    "summary_today": ("foms.api.measurement:get_today_kst", f"{_NEW}.routes.api:get_today_kst"),
    **_same(_API, "service.summary", "MEASUREMENT_PANEL_SAFETY_CAP"),
    **_same(_MODEL, "service.main_rows", "fetch_measurement_main_seed_rows", "build_measurement_main_rows"),
    **_same(_UNDATED, "service.undated", "MEASUREMENT_UNDATED_SCAN_BATCH", "MEASUREMENT_UNDATED_SCAN_LIMIT"),
    **_same(_VISIT, "service.visits", "is_visit_marked"),
    **_same(_WEB, "service.board", "get_or_compute_dashboard_slice"),
    **_same(_WEB, "service.delivery", "build_sales_delivery_by_ref"),
    **_same(_WEB, "service.board", "compute_measurement_product_items_build"),
    **_same(_WEB, "service.screen", "load_erp_shipment_settings"),
    # 옛 view 는 함수 안에서 불러 쓰므로 원래 모듈에, 새 코드는 쓰는 모듈에 바꿔 둔다.
    **_same("foms.services.erp_mobile_order_display", "service.phone_rows", "build_mobile_queue_batch_context"),
}

#: 글을 직접 읽어 보는 시험이 여는 파일과, 거기 있어야 하는 줄.
_FILES = {
    "SITE_MEMO_FILE": ("foms/web/measurement/dashboard.py", "foms/areas/measure/service/phone_rows.py"),
    # 화면 틀의 이름과, 이 화면만 쓰는 스타일.
    "PAGE_TEMPLATE": ("measurement/dashboard.html", "measure/page.html"),
    "PAGE_STYLE": ("css/measurement/foms-route-strip.css", "dist/measure.css"),
    "SITE_MEMO_LINE": ("_row.update(build_site_memo(_o))", "row.update(build_site_memo(order))"),
}

_TABLE = AreaPaths("measure", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def is_new() -> bool:
    """새 코드로 시험하는 중인가."""
    return "measure" in os.environ.get(AREAS_ENV, "").split(",")


def build_measurement_undated_row(order: Any) -> dict[str, Any]:
    """날짜 없는 주문의 목록 한 줄. 새 코드는 주문을 여는 주소를 routes 에서 붙인다."""
    if not is_new():
        from foms.services.measurement_undated import build_measurement_undated_row as old_row

        return old_row(order)
    from foms.areas.measure.routes.api import with_edit_url
    from foms.areas.measure.service.undated import build_measurement_undated_row as new_row

    return with_edit_url(new_row(order))


def mine_sources() -> list[tuple[str, str]]:
    """'내 것만' 조건을 SQL 로 거는 모듈마다의 (이름, 글)."""
    from foms.areas.measure.queries import scope
    from foms.services import measurement_read_model, measurement_undated
    from foms.web.measurement import dashboard

    modules = (scope,) if is_new() else (dashboard, measurement_read_model, measurement_undated)
    return [(module.__name__, inspect.getsource(module)) for module in modules]


def page_source() -> str:
    """화면 한 장을 그리는 함수들의 글을 모두 이은 것."""
    if not is_new():
        from foms.web.measurement import dashboard

        return inspect.getsource(dashboard.erp_measurement_dashboard)
    from foms.areas.measure.routes import page
    from foms.areas.measure.service import board, delivery, screen

    return "\n".join(inspect.getsource(module) for module in (page, screen, board, delivery))


def fingerprint_source(name: str) -> str:
    """담아 둔 조각의 이름을 만드는 값(``panel`` 이나 ``main``)을 적은 글."""
    if not is_new():
        text = page_source()
        return text[text.index(f"_{name}_fp = {{"):text.index(f"_{name}_key")]
    from foms.areas.measure.service import board

    text = inspect.getsource({"panel": board.date_cards, "main": board.list_rows}[name])
    shared = inspect.getsource(board._who) + (inspect.getsource(board._list_filters) if name == "main" else "")
    return text[text.index("fingerprint = {"):text.index("with phase(")] + shared
