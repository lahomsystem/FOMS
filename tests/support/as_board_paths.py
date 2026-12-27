"""AS 화면 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표.

스크립트는 이 표에 없다. 글자를 찾는 시험은 옛 스크립트를 읽고, 새 스크립트의 동작은
``tests/frontend/as_board/`` 가 옛것과 나란히 돌려 본다.
"""
from __future__ import annotations

from pathlib import Path
from types import ModuleType
from typing import Any

from tests.support import as_visits_paths
from tests.support.area_paths import ROOT, AreaPaths
from tests.support.as_visits_paths import file_places, same_names

_DISPLAY = "foms.services.as_dashboard_display"
_HELPERS = "foms.services.as_dashboard_helpers"
_WEB = "foms.web.cs.as_dashboard"
_BOARD = "foms.areas.as_board"

_CODE = {
    # 표시 값
    **same_names(
        _DISPLAY,
        f"{_BOARD}.service.link_drift",
        "_DRIFT_BANNER_CHIP_LIMIT _freelancer_ref_reader apply_schedule_link_drift_fields",
    ),
    **same_names(
        _DISPLAY, f"{_BOARD}.service.rows", "apply_as_dashboard_row_display_fields as_stage_badge_modifier"
    ),
    **same_names(_DISPLAY, f"{_BOARD}.service.sales_delivery_view", "apply_sales_delivery_display_fields"),
    **same_names(_DISPLAY, f"{_BOARD}.service.dates", "build_as_mobile_date_view"),
    **same_names(
        _DISPLAY,
        f"{_BOARD}.queries.photos",
        "as_thumb_enabled batch_resolve_as_compare_photos batch_resolve_as_thumbnail_urls",
    ),
    **same_names(
        "foms.services.orders.as_round_chart", f"{_BOARD}.service.round_chart", "build_as_round_chart_view"
    ),
    # 거르기 · 조회 조건
    **same_names(
        "foms.services.as_dashboard_filters",
        f"{_BOARD}.schemas.filters",
        "AsDashboardFilters parse_as_dashboard_filters",
    ),
    **same_names(
        _HELPERS,
        f"{_BOARD}.queries.expr",
        "_combined_as_content_expr _display_address_expr _erp_as_completed_condition"
        " _erp_as_incomplete_condition erp_as_scope_condition",
    ),
    **same_names(
        "foms.services.as_dashboard_read_model", f"{_BOARD}.queries.tabs", "build_as_tab_query_conditions"
    ),
    # AS 화면이 AS 내용 글을 다듬을 때 쓰는 함수의 정본
    "sanitize_canonical": (
        "foms.services.as_content_safety:sanitize_as_content_html",
        "foms.areas.as_visits.service.content:sanitize_as_content_html",
    ),
    # AS 화면을 여는 모듈
    "page_module": (_WEB, f"{_BOARD}.routes.page"),
    # AS 화면의 주문을 '내 것'으로 거르는 모듈
    "mine_filter_module": (_WEB, f"{_BOARD}.queries.page_orders"),
}

#: 만든 모듈이 아니라 그 이름을 읽어 쓰는 모듈을 적는다.
_PATCHES = {
    **same_names(_DISPLAY, f"{_BOARD}.queries.photos", "as_thumb_enabled build_file_view_url"),
    **same_names(
        _DISPLAY,
        f"{_BOARD}.service.rows",
        "sanitize_as_content_html apply_erp_display_fields_to_orders batch_resolve_as_thumbnail_urls"
        " apply_schedule_link_drift_fields apply_sales_delivery_display_fields",
    ),
    **same_names(_WEB, f"{_BOARD}.routes.panels", "_as_attachments_by_log_id"),
    **same_names(_WEB, f"{_BOARD}.service.page_move", "_ensure_dict"),
}

_NEW = "foms/areas/as_board"
_PARTIALS = "templates/cs/partials"
_NEW_TEMPLATES = "templates/as_board"
_COMPONENTS = "static/css/components"
_NEW_CSS = "frontend/as_board/css"

_TEMPLATES = {
    "templates/cs/as_dashboard.html": [f"{_NEW_TEMPLATES}/page.html"],
    f"{_PARTIALS}/as_dashboard_fragment.html": [f"{_NEW_TEMPLATES}/fragment.html"],
    f"{_PARTIALS}/as_dashboard_body.html": [
        f"{_NEW_TEMPLATES}/{name}.html" for name in ("body", "filters", "pc_table", "modals")
    ],
    f"{_PARTIALS}/as_mobile_controls.html": [f"{_NEW_TEMPLATES}/phone_controls.html"],
    f"{_PARTIALS}/as_mobile_order_card.html": [
        f"{_NEW_TEMPLATES}/phone_card.html",
        f"{_NEW_TEMPLATES}/phone_card_plain.html",
    ],
    f"{_PARTIALS}/as_mobile_summary.html": [f"{_NEW_TEMPLATES}/phone_summary.html"],
    f"{_PARTIALS}/as_mobile_v2_camera_bar.html": [f"{_NEW_TEMPLATES}/phone_camera_bar.html"],
    f"{_PARTIALS}/as_reintake_sheet.html": [f"{_NEW_TEMPLATES}/reintake_sheet.html"],
    f"{_PARTIALS}/as_round_chart.html": [
        f"{_NEW_TEMPLATES}/round_chart.html",
        f"{_NEW_TEMPLATES}/round_chart_round.html",
    ],
    f"{_PARTIALS}/as_card_detail_partial.html": [f"{_NEW_TEMPLATES}/card_detail.html"],
    f"{_PARTIALS}/as_timeline_partial.html": [f"{_NEW_TEMPLATES}/timeline.html"],
    f"{_PARTIALS}/as_push_confirm_modal.html": [f"{_NEW_TEMPLATES}/push_confirm.html"],
    f"{_PARTIALS}/tablet_as_compare_body.html": [f"{_NEW_TEMPLATES}/tablet_compare.html"],
}

_STYLES = {
    "static/css/contexts/cs/as-dashboard-body.css": [
        f"{_NEW_CSS}/{name}.css"
        for name in (
            "list",
            "filters",
            "drift",
            "people",
            "visit-windows",
            "cycles",
            "sales-delivery",
            "sales-delivery-assign",
            "drawing-request",
        )
    ],
    f"{_COMPONENTS}/foms-as-mobile-card.css": [
        f"{_NEW_CSS}/{name}.css" for name in ("phone-controls", "phone-card", "phone-card-parts", "phone-sheet")
    ],
    f"{_COMPONENTS}/foms-as-finish-ask.css": [f"{_NEW_CSS}/finish-ask.css"],
    f"{_COMPONENTS}/foms-as-round-chart.css": [f"{_NEW_CSS}/round-chart.css", f"{_NEW_CSS}/round-chart-parts.css"],
    f"{_COMPONENTS}/foms-as-timeline.css": [f"{_NEW_CSS}/timeline.css"],
    f"{_COMPONENTS}/foms-as-attachment-order.css": [f"{_NEW_CSS}/attachment-order.css"],
    f"{_COMPONENTS}/foms-as-close-no-visit.css": [f"{_NEW_CSS}/close-no-visit.css"],
}

_SERVER = {
    "foms/services/as_dashboard_display.py": [
        f"{_NEW}/queries/photos.py",
        f"{_NEW}/queries/linked_orders.py",
        *(f"{_NEW}/service/{name}.py" for name in ("link_drift", "sales_delivery_view", "dates", "rows")),
    ],
    "foms/services/as_dashboard_helpers.py": [f"{_NEW}/queries/expr.py"],
    "foms/web/cs/as_dashboard.py": [
        f"{_NEW}/schemas/page_values.py",
        *(f"{_NEW}/queries/{name}.py" for name in ("attachments", "page_orders", "page_search")),
        *(f"{_NEW}/service/{name}.py" for name in ("page_move", "page_list")),
        f"{_NEW}/routes/panels.py",
        f"{_NEW}/routes/page.py",
    ],
}

#: 템플릿 안에 적히는 이름. 싣는 줄과 include 줄을 찾는 시험이 쓴다.
_NAMES_IN_PAGE = {
    **{
        old: (old, "dist/as-board.js")
        for old in (
            "js/cs/as-dashboard.js",
            "js/cs/as-push-confirm.js",
            "js/cs/as-finish-ask.js",
            "js/orders/erp-as-cancel.js",
            "js/orders/erp-as-close-no-visit.js",
            "js/cs/as-attachment-order.js",
            "js/cs/as-dashboard-columns.js",
            "js/foms/tablet-as-compare.js",
            "js/foms/as-camera-bar.js",
            "js/cs/as-dashboard-drawing-request.js",
            "js/cs/as-reintake-sheet.js",
        )
    },
    **{
        old: (old, "dist/as-board.css")
        for old in ("css/contexts/cs/as-dashboard-body.css", "css/components/foms-as-mobile-card.css")
    },
    "cs/partials/as_push_confirm_modal.html": (
        "cs/partials/as_push_confirm_modal.html",
        "as_board/push_confirm.html",
    ),
    "cs/partials/as_mobile_order_card.html": (
        "cs/partials/as_mobile_order_card.html",
        "as_board/phone_card.html",
    ),
    "cs/partials/as_mobile_controls.html": (
        "cs/partials/as_mobile_controls.html",
        "as_board/phone_controls.html",
    ),
    "cs/partials/as_mobile_summary.html": (
        "cs/partials/as_mobile_summary.html",
        "as_board/phone_summary.html",
    ),
    "cs/partials/tablet_as_compare_body.html": (
        "cs/partials/tablet_as_compare_body.html",
        "as_board/tablet_compare.html",
    ),
    "cs/as_dashboard.html": ("cs/as_dashboard.html", "as_board/page.html"),
}

_TABLE = AreaPaths(
    "as_board",
    _CODE,
    _PATCHES,
    {**file_places({**_SERVER, **_TEMPLATES, **_STYLES}), **_NAMES_IN_PAGE},
)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def name_in_page(old_name: str) -> str:
    """템플릿 안에 적힌 옛 이름을 적으면 지금 시험할 템플릿에 적힌 이름을 준다."""
    if old_name in _NAMES_IN_PAGE:
        return _TABLE.get(old_name)
    return as_visits_paths.name_in_page(old_name)


def files(old_path: str) -> list[Path]:
    """옛 파일 경로를 적으면 지금 시험할 파일들을 차례대로 준다.

    AS 화면이 함께 쓰는 AS 방문 구역의 파일은 그 구역 표에서, 두 표에 다 없는 파일은 적은 자리에서 찾는다.
    """
    if old_path in _TABLE.files:
        return [ROOT / path for path in _TABLE.get(old_path)]
    if old_path in as_visits_paths.FILE_NAMES:
        return as_visits_paths.files(old_path)
    return [ROOT / old_path]


def source(old_path: str) -> str:
    """옛 파일 경로를 적으면 지금 시험할 파일들의 글을 이어서 준다."""
    return "\n".join(path.read_text(encoding="utf-8") for path in files(old_path))
