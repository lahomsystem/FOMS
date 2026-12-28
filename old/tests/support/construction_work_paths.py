"""시공 처리 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_API = "foms.api.construction"
_NEW = "foms.areas.construction_work"

_CODE = {
    # 시공 처리 취소
    "LABELS": ("foms.services.construction.undo:LABELS", f"{_NEW}.service.undo:LABELS"),
    "undo_view": ("foms.services.construction.undo:undo_view", f"{_NEW}.service.undo:undo_view"),
    # 이번 방문에 시공할 제품
    "_mine_only": (f"{_API}.item_done:_mine_only", f"{_NEW}.routes.visit_items:_mine_only"),
}

_PATCHES = {
    # 시공 시작 · 완료
    "start_save": (f"{_API}.orders:execute_order_mutation", f"{_NEW}.service.start:execute_order_mutation"),
    "complete_save": (f"{_API}.orders:transition_order", f"{_NEW}.service.complete:transition_order"),
    "complete_today": (f"{_API}.orders:get_today_kst", f"{_NEW}.service.complete:get_today_kst"),
    "complete_notify_partner": (
        f"{_API}.orders:notify_partner_construction_done", f"{_NEW}.service.complete:notify_partner_construction_done"),
    "complete_notify_done": (f"{_API}.orders:notify_construction_done", f"{_NEW}.service.complete:notify_construction_done"),
    # 제품별 방문
    "visit_notify_partner": (
        f"{_API}.item_done:notify_partner_construction_done", f"{_NEW}.service.visit_finish:notify_partner_construction_done"),
    "visit_notify_done": (f"{_API}.item_done:notify_construction_done", f"{_NEW}.service.visit_finish:notify_construction_done"),
    "visit_save": (f"{_API}.item_done:execute_order_mutation", f"{_NEW}.service.visit_partial:execute_order_mutation"),
    "visit_complete_save": (f"{_API}.item_done:transition_order", f"{_NEW}.service.complete:transition_order"),
    "visit_items_db": (f"{_API}.item_done:get_db", f"{_NEW}.routes.visit_items:get_db"),
    # 시공 불가. 주소가 모듈을 거쳐 부르므로 그 모듈에서 바꾼다.
    "production_visit_fail_applies": (
        f"{_API}.visit_fail:production_visit_fail_applies", f"{_NEW}.service.visit_fail:production_visit_fail_applies"),
    "fail_save": (f"{_API}.orders:transition_order", f"{_NEW}.service.fail:transition_order"),
    "visit_fail_save": (f"{_API}.visit_fail:execute_order_mutation", f"{_NEW}.service.visit_fail:execute_order_mutation"),
    # 시공 처리 취소
    "undo_save": ("foms.services.construction.undo:transition_order", f"{_NEW}.service.undo:transition_order"),
    "undo_notify_done": (f"{_API}.undo:notify_construction_undone", f"{_NEW}.routes.undo:notify_construction_undone"),
    "undo_notify_partner": (
        f"{_API}.undo:notify_partner_construction_undone", f"{_NEW}.routes.undo:notify_partner_construction_undone"),
    "as_room_send": ("foms.api.cs.as_construction_push:dispatch_order_event", f"{_NEW}.service.as_room_push:dispatch_order_event"),
}

_TABLE = AreaPaths("construction_work", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
