"""확정 도면 펜 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_API = "foms.api.drawing.final_pen"
_NEW_API = "foms.areas.drawing_pen.routes.final_pen"
_SAVE = "foms.services.orders.final_pen_save"
_NEW_SAVE = "foms.areas.drawing_pen.service.final_pen_save"
_TRANSFER = "foms.api.drawing.erp_orders_drawing"
_NEW_TRANSFER = "foms.areas.drawing_handoff.service.transfer"

_CODE = {
    # 주소가 실제로 부르는 저장 모듈. 새 주소가 옛 모듈을 아직 빌려 쓰는 동안에도 맞도록, 새 주소가 쥔 모듈을 그대로 읽는다.
    "final_pen_save": (_SAVE, f"{_NEW_API}:pen"),
    "PEN_BASE_FIELD": (f"{_SAVE}:PEN_BASE_FIELD", f"{_NEW_SAVE}:PEN_BASE_FIELD"),
    "PEN_NOTE_FIELD": (f"{_SAVE}:PEN_NOTE_FIELD", f"{_NEW_SAVE}:PEN_NOTE_FIELD"),
    "keep_picked_identity": (f"{_SAVE}:keep_picked_identity", f"{_NEW_SAVE}:keep_picked_identity"),
    "lock_order_row": (f"{_API}:lock_order_row", f"{_NEW_API}:lock_order_row"),
}

#: 저장 모듈 안의 이름(``get_storage`` 등)은 ``final_pen_save`` 모듈에서 바꾼다.
_PATCHES = {
    "lock_order_row": (f"{_API}:lock_order_row", f"{_NEW_API}:lock_order_row"),
    "perform_drawing_transfer": (f"{_API}:perform_drawing_transfer", f"{_NEW_API}:perform_drawing_transfer"),
    # 펜 저장이 부르는 도면 전달의 쓰기와 알림
    "execute_single_order_write": (f"{_TRANSFER}:execute_single_order_write", f"{_NEW_TRANSFER}:execute_single_order_write"),
    "notify_partner_drawing_ready": (
        f"{_TRANSFER}:notify_partner_drawing_ready",
        f"{_NEW_TRANSFER}_after:notify_partner_drawing_ready",
    ),
}

_FILES = {
    # static 아래 경로. 새 화면이 아직 없어 새 자리는 비워 둔다.
    "PEN_SCRIPT": ("js/drawing/foms-drawing-final-pen.js", ""),
    "ZOOM_SCRIPT": ("js/drawing/foms-drawing-final-pen-zoom.js", ""),
    "NOTE_SCRIPT": ("js/drawing/foms-drawing-final-pen-note.js", ""),
    # templates 아래 경로
    "PEN_TEMPLATE": ("drawing/partials/workbench_final_pen.html", ""),
}

_TABLE = AreaPaths("drawing_pen", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
