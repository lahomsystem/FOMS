"""받은 요청의 시험이 바꿔 끼우는 모듈마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_OLD, _NEW = "foms.services.erp_actions", "foms.areas.order_inbox.service"

_TABLE = AreaPaths("order_inbox", {
    "api_runners": ("foms.api.erp_action_runners", f"{_NEW}.run_handlers"),
    "RUNNERS": ("foms.api.erp_action_runners:RUNNERS", f"{_NEW}.run_handlers:RUNNERS"),
    "views": (f"{_OLD}.views", f"{_NEW}.views"),
    "preview": (f"{_OLD}.preview", f"{_NEW}.preview"),
    "lifecycle": (f"{_OLD}.lifecycle", f"{_NEW}.lifecycle"),
    "registry": (f"{_OLD}.registry", f"{_NEW}.registry"),
    "field_record": ("foms.api.orders.field_update", "foms.areas.order_field.service.field_record"),
}, {}, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
