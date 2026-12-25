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

_CODE = {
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
    "list_production_ids": ("foms.web.drawing.workbench:fetch_production_tab_order_ids",
                            "foms.areas.drawing_workbench.routes.list_page:fetch_production_tab_order_ids"),
    "stray_rows": (f"{_DISPLAY[0]}:stray_drawing_rows", f"{_DISPLAY[1]}:stray_drawing_rows"),
    "as_media_round": (f"{_AS_ROWS[0]}:current_round", f"{_QUERIES}.as_rows:current_round"),
    "as_media_reception": (f"{_AS_ROWS[0]}:current_reception_entry", f"{_QUERIES}.as_rows:current_reception_entry"),
    "as_search_freelancer": (f"{_OLD}.as_search:is_list_freelancer", f"{_QUERIES}.as_search:is_list_freelancer"),
}

_TABLE = AreaPaths("drawing_workbench", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
