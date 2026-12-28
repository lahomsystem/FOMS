"""AS 기사 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

import pytest

from tests.support.area_paths import AreaPaths

_BOARD = "foms.services.construction.as_board"
_NEW_BOARD = "foms.areas.as_installer.service.board"
_DETAIL = "foms.services.construction.as_installer_detail"
_NEW_DETAIL = "foms.areas.as_installer.service.detail"
_DONE = "foms.services.orders.as_installer_done"
_NEW_DONE = "foms.areas.as_installer.service.as_done"
_DONE_API = "foms.api.cs.as_installer_done"
_NEW_DONE_CHANGES = "foms.areas.as_installer.service.done_changes"
_PAGE = "foms.web.cs.as_installer_page"
_NEW_PAGE = "foms.areas.as_installer.routes.page"
_REGION = "foms.areas.construction_home.service.address_region"

_CODE = {
    # 목록과 누가 정할 수 있는지
    "REGION_OTHER": (f"{_BOARD}:REGION_OTHER", f"{_REGION}:REGION_OTHER"),
    "address_city": (f"{_BOARD}:address_city", f"{_REGION}:address_city"),
    "address_dong": (f"{_BOARD}:address_dong", f"{_REGION}:address_dong"),
    "installer_verdict_denial": (f"{_BOARD}:installer_verdict_denial", f"{_NEW_BOARD}:installer_verdict_denial"),
    "is_my_as": (f"{_BOARD}:is_my_as", f"{_NEW_BOARD}:is_my_as"),
    "round_verdict": (f"{_BOARD}:round_verdict", f"{_NEW_BOARD}:round_verdict"),
    "week_range": (f"{_BOARD}:week_range", f"{_NEW_BOARD}:week_range"),
    "_short_content": (f"{_BOARD}:_short_content", f"{_NEW_BOARD}:_short_content"),
    # 한 건 상세
    "build_installer_detail": (f"{_DETAIL}:build_installer_detail", f"{_NEW_DETAIL}:build_installer_detail"),
    "_as_drawings": (f"{_DETAIL}:_as_drawings", f"{_NEW_DETAIL}:_as_drawings"),
    "_has_past_as": (f"{_DETAIL}:_has_past_as", f"{_NEW_DETAIL}:_has_past_as"),
    "_main_and_history": (f"{_DETAIL}:_main_and_history", f"{_NEW_DETAIL}:_main_and_history"),
    # 기사 완료 표시
    "INSTALLER_DONE_KEY": (f"{_DONE}:INSTALLER_DONE_KEY", f"{_NEW_DONE}:INSTALLER_DONE_KEY"),
    "can_modify_installer_done": (f"{_DONE}:can_modify_installer_done", f"{_NEW_DONE}:can_modify_installer_done"),
    "installer_done_entry": (f"{_DONE}:installer_done_entry", f"{_NEW_DONE}:installer_done_entry"),
    "mark_installer_done": (f"{_DONE}:mark_installer_done", f"{_NEW_DONE}:mark_installer_done"),
}

_PATCHES = {
    "_deny_message": (f"{_DONE_API}:_deny_message", f"{_NEW_DONE_CHANGES}:deny_message"),
    "_audit_as": (f"{_DONE_API}:_audit_as", f"{_NEW_DONE_CHANGES}:_audit_as"),
    "resolve_shell_variant_cached": (f"{_PAGE}:resolve_shell_variant_cached", f"{_NEW_PAGE}:resolve_shell_variant_cached"),
    "is_mobile_v2_shell": (f"{_PAGE}:is_mobile_v2_shell", f"{_NEW_PAGE}:is_mobile_v2_shell"),
}

_FILES = {
    # templates 아래 경로. 온 화면 · 본문 · 상세 조각.
    "PAGE_TEMPLATE": ("cs/as_installer.html", "as_installer/page.html"),
    "BODY_TEMPLATE": ("cs/partials/as_installer_body.html", "as_installer/body.html"),
    "DETAIL_TEMPLATE": ("cs/partials/as_installer_detail.html", "as_installer/detail.html"),
}

_TABLE = AreaPaths("as_installer", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def pretend_phone(monkeypatch: pytest.MonkeyPatch) -> None:
    """폰으로 보고 있다고 여기게 한다.

    ``/erp/as`` 는 AS 구역의 주소라 새 코드로 시험할 때도 옛 함수를 부른다. 그래서 옛 자리는 늘 함께 바꾼다.
    """
    answers = {"resolve_shell_variant_cached": lambda _uid: "v2", "is_mobile_v2_shell": lambda _variant: True}
    for name, answer in answers.items():
        monkeypatch.setattr(f"{_PAGE}.{name}", answer)
        monkeypatch.setattr(*patch_target(name), answer)
