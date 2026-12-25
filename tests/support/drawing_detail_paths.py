"""도면 상세 구역 시험이 부르거나 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_PAGE = "foms.web.drawing.workbench"
_BLUEPRINT = "foms.services.orders.blueprint_projection"
_NEW = "foms.areas.drawing_detail"

_CODE = {
    "_build_handoff_files": (f"{_PAGE}:_build_handoff_files", f"{_NEW}.routes.detail_page:_build_handoff_files"),
    "_build_order_change_line": (f"{_PAGE}:_build_order_change_line", f"{_NEW}.service.detail_order_change:_build_order_change_line"),
    "build_customer_send_view": (f"{_PAGE}:build_customer_send_view", f"{_NEW}.service.detail_cards:build_customer_send_view"),
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.service.detail_page:{name}")
       for name in ("_event_target_files", "_history_event_at_text", "_history_file_names", "_revision_reference_files", "_target_files_text")},
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.service.detail_page:{name.lstrip('_')}")
       for name in ("_build_detail_history", "_build_handoff_thread")},
    **{name: (f"{_BLUEPRINT}:{name}", f"{_NEW}.service.blueprint:{name}")
       for name in ("clear_current_blueprint", "derive_object_key", "get_current_blueprint", "set_current_blueprint")},
    **{name: (f"{_BLUEPRINT}:{name}", f"{_NEW}.service.blueprint_backfill:{name}")
       for name in ("apply_blueprint_backfill", "classify_blueprint_scalar", "remove_backfill_projection", "verify_blueprint_coverage")},
}

_PATCHES = {
    "detail_render": (f"{_PAGE}:render_template", f"{_NEW}.routes.detail_page:render_template"),
    "detail_fix_progress": (f"{_PAGE}:fix_progress_view", f"{_NEW}.service.detail_cards:fix_progress_view"),
}

_TABLE = AreaPaths("drawing_detail", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
