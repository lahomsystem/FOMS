"""네이버 주문서 옆 칸 시험이 쓰는 이름 가운데 손으로 적어야 하는 자리만 담은 표.

함수와 상수는 ``tests/support/naver_old_names.py`` 가 옮긴 표를 읽어 스스로 찾는다. 스스로 못 찾는 것만 여기에 적는다.
새 이름은 "모듈:이름" 이고, 고치는 법은 그 파일 맨 위에 있다.
"""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths, CodePlace, FilePlace

_CODE: dict[str, CodePlace] = {}
_PATCHES: dict[str, CodePlace] = {}
_FILES: dict[str, FilePlace] = {
    # 템플릿은 templates 아래 경로, CSS · JS 는 static 아래 경로.
    "DOCK_TEMPLATE": ("orders/partials/naver_origin_dock.html", "naver_dock/origin.html"),
    "COUPON_CSS": ("css/orders/erp-naver-coupon.css", "dist/naver-dock.css"),
    "DOCK_CSS": ("css/orders/erp-naver-dock.css", "dist/naver-dock.css"),
    "COUPON_JS": ("js/orders/erp-naver-coupon.js", "dist/naver-dock.js"),
    "DOCK_JS": ("js/orders/erp-naver-dock.js", "dist/naver-dock.js"),
}

TABLE = AreaPaths("naver_dock", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return TABLE.patch_target(name)
