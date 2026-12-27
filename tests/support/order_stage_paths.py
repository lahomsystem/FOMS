"""주문 단계 바꾸기 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_stage"

_TABLE = AreaPaths("order_stage", {
    "refusal_body": ("flask:jsonify", "builtins:dict"),  # 완료를 거절할 때 돌려주는 본문 모양
}, {
    "complete_order_as_cs": ("foms.api.orders.status:complete_order_as_cs", f"{_NEW}.service.status:complete_order_as_cs"),
    "get_today_kst": ("foms.api.orders:get_today_kst", f"{_NEW}.routes.status:get_today_kst"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
