"""도면 작업 목록 구역 시험이 부르는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import re
from pathlib import Path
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

_PARTS = "drawing/partials"
_PLACES = ("templates/drawing/partials", "templates/drawing_workbench")
_LINKS = "css/contexts/drawing"
_SCRIPTS = "js/drawing/workbench"
_FILES = {
    # templates 아래 경로.
    "LIST_PAGE": ("drawing/workbench_dashboard.html", "drawing_workbench/workbench_dashboard.html"),
    "LIST_FRAGMENT": (f"{_PARTS}/workbench_dashboard_fragment.html", "drawing_workbench/workbench_dashboard_fragment.html"),
    "LIST_BODY": (f"{_PARTS}/workbench_dashboard_body.html", "drawing_workbench/workbench_dashboard_body.html"),
    "BOARD": (f"{_PARTS}/workbench_board_b4.html", "drawing_workbench/workbench_board_b4.html"),
    # 두 템플릿을 고르는 코드. 저장소 맨 위에서 본 경로.
    "LIST_ROUTE": ("foms/web/drawing/workbench.py", "foms/areas/drawing_workbench/routes/list_page.py"),
    # 화면에 싣는 파일. static 아래 경로이고, 스크립트는 싣는 차례대로 적는다.
    "BOARD_STYLE": (f"{_LINKS}/workbench-board-b4.css", "dist/drawing-workbench-board-b4.css"),
    "LIST_SCRIPT": (f"{_SCRIPTS}-dashboard.js", "dist/drawing-workbench-dashboard.js"),
    "BOARD_SCRIPTS": (tuple(f"{_SCRIPTS}-board-{name}.js" for name in ("data", "render", "actions", "as-search")),
                      ("dist/drawing-workbench-board.js",)),
    # 화면을 막지 않고 싣는다는 표시. 모듈은 적지 않아도 늦게 돈다.
    "BOARD_SCRIPT_WAITS": ("defer", 'type="module"'),
    "GALLERY_SCRIPT": ("js/foms/tablet-drawing-gallery.js", "dist/drawing-workbench-tablet-gallery.js"),
    "REVIEW_SCRIPT": ("js/foms/tablet-drawing-review.js", "dist/drawing-workbench-tablet-review.js"),
    "GALLERY_SCRIPT_WAITS": ("defer", 'type="module"'),
    # 목록과 날짜 판에 싣는 요청 서랍의 모양과 스크립트.
    "REQUEST_DRAWER_FILES": ((f"{_LINKS}/workbench-request-drawer.css", "js/drawing/workbench-request-drawer.js",
                              "js/drawing/workbench-request-drawer-live.js"),
                             ("dist/drawing-base-workbench-request-drawer.css", "dist/drawing-base-request-drawer.js")),
    # 눌러도 줄을 누른 것으로 치지 않는 자리에 적는 글.
    "STAYS_ON_LIST": ('onclick="event.stopPropagation();"', "data-dw-stay"),
    # 저장소 맨 위에서 본 템플릿 경로.
    **{name: (f"{_PLACES[0]}/{file}.html", f"{_PLACES[1]}/{file}.html")
       for name, file in (("PHONE_CONTROLS", "drawing_mobile_controls"), ("PHONE_QUEUE", "workbench_mobile_queue"),
                          ("PHONE_CARD", "workbench_mobile_queue_card"), ("TABLET_GALLERY", "tablet_gallery_body"),
                          ("TABLET_SHEET", "tablet_sheet_body"))},
    # 사람이 고치는 원본. 저장소 맨 위에서 본 경로.
    "BOARD_STYLE_SOURCE": (f"static/{_LINKS}/workbench-board-b4.css", "frontend/drawing_workbench/css/board-b4.css"),
    "HANDOVER_BADGE_CSS": (f"static/{_LINKS}/handover-badge.css", "frontend/drawing_workbench/css/handover-badge.css"),
    "LIST_STYLE_SOURCES": ((f"templates/{_PARTS}/workbench_dashboard_styles.html",),
                           ("frontend/drawing_workbench/css/dashboard-table.css", "frontend/drawing_workbench/css/dashboard-phone.css")),
}

_TABLE = AreaPaths("drawing_workbench", _CODE, _PATCHES, _FILES)

_ROOT = Path(__file__).resolve().parents[2]
#: 목록 본문에서 떼어 낸 조각. 옛 본문에는 한 파일에 들어 있다.
_PIECE = re.compile(r"\{% include '(drawing_workbench/workbench_dashboard_(?:process_map|filters|table|pages|assign_modals)\.html)' %\}")


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def list_body_text() -> str:
    """목록 본문 템플릿의 글. 새것은 떼어 낸 조각을 제자리에 펼쳐서 준다."""
    def read(name: str) -> str:
        return (_ROOT / "templates" / name).read_text(encoding="utf-8")

    return _PIECE.sub(lambda found: read(found[1]), read(_TABLE.get("LIST_BODY")))


def list_style_text() -> str:
    """목록의 모양을 적은 글."""
    return "\n".join((_ROOT / name).read_text(encoding="utf-8") for name in _TABLE.get("LIST_STYLE_SOURCES"))


def template_text(rel: str) -> str:
    """저장소 맨 위에서 본 템플릿의 글. 목록 본문이면 조각까지 펼친다."""
    return list_body_text() if rel == f"templates/{_TABLE.get('LIST_BODY')}" else (_ROOT / rel).read_text(encoding="utf-8")
