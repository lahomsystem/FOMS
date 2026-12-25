"""네이버 주문 처리 화면 시험이 쓰는 이름 가운데 손으로 적어야 하는 자리만 담은 표.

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
    "PAGE_TEMPLATE": ("admin/naver_workbench.html", "naver_desk/workbench.html"),
    "DETAIL_TEMPLATE": ("admin/partials/naver_workbench_detail.html", "naver_desk/pane/detail.html"),
    "PANE_TEMPLATE": ("admin/partials/naver_workbench_pane.html", "naver_desk/pane/pane.html"),
    "SEEK_TEMPLATE": ("admin/partials/naver_workbench_seek.html", "naver_desk/pane/seek.html"),
    "PAGE_CSS": ("css/admin/naver-workbench.css", "dist/naver-desk.css"),
    "PAGE_JS": ("js/admin/naver-workbench.js", "dist/naver-desk.js"),
}

TABLE = AreaPaths("naver_desk", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return TABLE.patch_target(name)
