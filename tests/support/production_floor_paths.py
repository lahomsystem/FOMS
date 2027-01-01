"""생산 현장 구역 시험이 부르거나 바꿔치기하는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

import pytest

from tests.support.area_paths import AreaPaths

_FLOOR = "foms.areas.production_floor"
_BASE = "foms.areas.production_base"
_OLD_HOME = "foms.web.production.home"
_OLD_THUMB = "foms.web.production.part_thumb"

_CODE = {
    "pending_for": ("foms.api.production.alarms:pending_for", f"{_FLOOR}.queries.alarms:pending_for"),
    "home_read_model": ("foms.services.production_home_read_model:", f"{_BASE}.service.production_home_read_model:"),
}

#: 만든 자리가 아니라 그 이름을 읽어 쓰는 자리다. 새 코드는 첫 화면을 여러 파일로 나눠 자리가 이름마다 다르다.
_PATCHES = {
    "build_part_board": (f"{_OLD_HOME}:build_part_board", f"{_FLOOR}.routes.home_parts:build_part_board"),
    "_part_screen": (f"{_OLD_HOME}:_part_screen", f"{_FLOOR}.routes.home:part_screen"),
    "build_production_sheet_view": (f"{_OLD_HOME}:build_production_sheet_view", f"{_FLOOR}.routes.sheet:build_production_sheet_view"),
    "render_template": (f"{_OLD_HOME}:render_template", f"{_FLOOR}.routes.home:render_template"),
    "mine_only": (f"{_OLD_HOME}:production_home_mine_only", f"{_FLOOR}.routes.home:production_home_mine_only"),
    "mine_only_days": (f"{_OLD_HOME}:production_home_mine_only", f"{_FLOOR}.routes.home_days:production_home_mine_only"),
    "_ETAG_VOLATILE": (f"{_OLD_HOME}:_ETAG_VOLATILE", f"{_FLOOR}.routes.home:_ETAG_VOLATILE"),
    "part_view_mode": (f"{_OLD_HOME}:part_view_mode", f"{_FLOOR}.routes.home_ask:part_view_mode"),
    "board_now": ("foms.services.production.part_board:now_utc_naive", f"{_BASE}.service.part_board:now_utc_naive"),
    "PART_BOARD_CARD_CAP": ("foms.services.production.part_board:PART_BOARD_CARD_CAP", f"{_BASE}.service.part_board:PART_BOARD_CARD_CAP"),
    "PRODUCTION_KANBAN_MAX_ROWS": (
        "foms.services.production_home_read_model:PRODUCTION_KANBAN_MAX_ROWS",
        f"{_BASE}.service.production_home_read_model:PRODUCTION_KANBAN_MAX_ROWS",
    ),
    "can_write_production": (
        "foms.services.production.part_access:can_write_production", f"{_BASE}.service.part_access:can_write_production",
    ),
    "pc_part_view_mode": ("foms.services.production.pc_view:part_view_mode", f"{_BASE}.service.pc_view:part_view_mode"),
    "as_factory_text": ("foms.services.production.revisit_rows:as_factory_text", f"{_FLOOR}.service.revisit_rows:as_factory_text"),
    "mine_only_defects": (
        "foms.services.production.defect_board_read:production_home_mine_only",
        f"{_BASE}.service.defect_board_read:production_home_mine_only",
    ),
    "BASIC_WORDS": ("foms.services.production.part_constants:BASIC_WORDS", f"{_BASE}.service.part_constants:BASIC_WORDS"),
    "get_storage": (f"{_OLD_THUMB}:get_storage", f"{_FLOOR}.routes.part_thumb:get_storage"),
    "schedule_part_thumb": (f"{_OLD_THUMB}:schedule_part_thumb", f"{_FLOOR}.routes.part_thumb:schedule_part_thumb"),
    "schedule_part_view": (f"{_OLD_THUMB}:schedule_part_view", f"{_FLOOR}.routes.part_thumb:schedule_part_view"),
    "render_part_view": (f"{_OLD_THUMB}:render_part_view", f"{_FLOOR}.routes.part_thumb:render_part_view"),
    "render_part_thumb": (f"{_OLD_THUMB}:render_part_thumb", f"{_FLOOR}.routes.part_thumb:render_part_thumb"),
}

_TABLE = AreaPaths("production_floor", _CODE, _PATCHES, {})


def place(name: str) -> Any:
    """지금 시험하는 코드(옛것이나 새것)의 함수나 모듈을 준다."""
    return _TABLE.get(name)


def current(name: str) -> Any:
    """바꿔치기할 이름에 지금 들어 있는 것을 준다."""
    return getattr(*_TABLE.patch_target(name))


def swap(monkeypatch: pytest.MonkeyPatch, name: str, new: Any) -> None:
    """지금 시험하는 코드에서 그 이름을 ``new`` 로 바꿔치기한다."""
    monkeypatch.setattr(*_TABLE.patch_target(name), new)


def show_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    """첫 화면과 읽기 모델에서 '내 주문만' 거르기를 끈다."""
    monkeypatch.setattr(place("home_read_model"), "production_home_mine_only", lambda user: False)
    for name in ("mine_only", "mine_only_days"):
        swap(monkeypatch, name, lambda user: False)
