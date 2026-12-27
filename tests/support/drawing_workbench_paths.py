"""도면 작업 목록 구역 시험이 부르는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.drawing"
_NEW = "foms.areas.drawing_workbench.service"
_ROWS = (f"{_OLD}.request_drawer_rows", f"{_NEW}.request_drawer_rows")
_QUERIES = "foms.areas.drawing_workbench.queries"
_LIST = ("foms.services.drawing_workbench_read_model", f"{_QUERIES}.read_model")
_DISPLAY = ("foms.services.drawing_workbench_display", f"{_NEW}.display")
_AS_ROWS = ("foms.services.drawing_workbench_as_rows", f"{_NEW}.as_rows")

_PAGE = "foms.web.drawing.workbench"
_BOARD = "foms.web.drawing.workbench_board"
_TURN = "foms.areas.drawing_base.service.turn"

_CODE = {
    "list_orders_module": (_PAGE, f"{_QUERIES}.list_page"),
    "handover_badge_fields": ("foms.web.drawing.workbench_handover_badge:handover_badge_fields",
                              f"{_NEW}.handover_badge:handover_badge_fields"),
    "_build_drawing_turn": (f"{_PAGE}:_build_drawing_turn", f"{_TURN}:build_drawing_turn"),
    "_row_queue_scope": (f"{_PAGE}:_row_queue_scope", f"{_NEW}.list_rows:_row_queue_scope"),
    "_row_latest_fields": (f"{_PAGE}:_row_latest_fields", f"{_NEW}.list_row_events:row_latest_fields"),
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.list_status:{name.lstrip('_')}")
       for name in ("_drawing_row_status_label", "_drawing_wizard_has_saved_work", "_workbench_bucket")},
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.list_filter:{name.lstrip('_')}")
       for name in ("HANDOVER_WAIT_STATUS", "WORKBENCH_OPEN_BUCKETS", "_filter_workbench_rows", "_workbench_row_in_queue",
                    "_workbench_stats")},
    **{name: (f"{_BOARD}:{name}", f"{_NEW}.board:{name}")
       for name in ("PRODUCTION_DAYS_AHEAD", "PRODUCTION_DAYS_BEHIND", "board_row", "board_state", "build_board_b4", "off_days",
                    "production_board_row", "production_window", "remake_chip", "week_days")},
    "request_drawer": (f"{_OLD}.request_drawer", f"{_NEW}.request_drawer"),
    "tablet_pc_same": (f"{_OLD}.tablet_pc_same", f"{_NEW}.tablet_pc_same"),
    **{name: (f"{_ROWS[0]}:{name}", f"{_ROWS[1]}:{name}")
       for name in ("PAIR_WINDOW_SECONDS", "build_items", "_open_url", "_sales_requests")},
    **{name: (f"{_LIST[0]}:{name}", f"{_LIST[1]}:{name}")
       for name in ("DRAWING_WORKBENCH_SEED_CAP", "_production_flagged_filter", "build_drawing_queue_filter",
                    "build_production_tab_filter", "fetch_board_production_rows", "fetch_drawing_seed_order_ids",
                    "fetch_production_tab_order_ids", "hydrate_with_production_count")},
    **{name: (f"{_DISPLAY[0]}:{name}", f"{_DISPLAY[1]}:{name}")
       for name in ("build_stray_drawing_files", "pick_row_thumbnail_url", "resolve_row_image_list")},
    **{name: (f"{_AS_ROWS[0]}:{name}", f"{_AS_ROWS[1]}:{name}") for name in ("_files_view", "build_as_media")},
    "_sheet_transfer_replaced_count": ("foms.web.drawing.tablet_sheet:_sheet_transfer_replaced_count",
                                       f"{_NEW}.tablet_sheet:_sheet_transfer_replaced_count"),
}

_PATCHES = {
    "list_production_ids": (f"{_PAGE}:fetch_production_tab_order_ids",
                            f"{_NEW}.list_page:fetch_production_tab_order_ids"),
    "list_render": (f"{_PAGE}:render_template", "foms.areas.drawing_workbench.routes.list_page:render_template"),
    "list_cache": (f"{_PAGE}:get_or_compute_dashboard_slice", f"{_NEW}.list_page:get_or_compute_dashboard_slice"),
    "row_is_on_hold": (f"{_PAGE}:erp_row_is_on_hold", f"{_NEW}.list_rows:erp_row_is_on_hold"),
    "stray_rows": (f"{_DISPLAY[0]}:stray_drawing_rows", f"{_DISPLAY[1]}:stray_drawing_rows"),
    "as_media_round": (f"{_AS_ROWS[0]}:current_round", f"{_QUERIES}.as_rows:current_round"),
    "as_media_reception": (f"{_AS_ROWS[0]}:current_reception_entry", f"{_QUERIES}.as_rows:current_reception_entry"),
    "as_search_freelancer": (f"{_OLD}.as_search:is_list_freelancer", f"{_QUERIES}.as_search:is_list_freelancer"),
}

_PARTS = ("templates/drawing/partials", "templates/drawing_workbench")

_FILES = {
    **{name: (f"{_PARTS[0]}/{file}.html", f"{_PARTS[1]}/{file}.html")
       for name, file in (("PHONE_CONTROLS", "drawing_mobile_controls"), ("PHONE_QUEUE", "workbench_mobile_queue"),
                          ("PHONE_CARD", "workbench_mobile_queue_card"), ("TABLET_GALLERY", "tablet_gallery_body"),
                          ("TABLET_SHEET", "tablet_sheet_body"))},
    "HANDOVER_BADGE_CSS": ("static/css/contexts/drawing/handover-badge.css", "frontend/drawing_workbench/css/handover-badge.css"),
    # asset_url 에 적는 주소
    "GALLERY_SCRIPT": ("js/foms/tablet-drawing-gallery.js", "dist/drawing-workbench-tablet-gallery.js"),
    "REVIEW_SCRIPT": ("js/foms/tablet-drawing-review.js", "dist/drawing-workbench-tablet-review.js"),
    # 화면을 다 읽은 뒤에 돌게 하는 글. module 은 이 글만으로 늦게 돈다.
    "GALLERY_SCRIPT_WAITS": ("defer", 'type="module"'),
}

_TABLE = AreaPaths("drawing_workbench", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
