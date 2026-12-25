"""제작 단계 시험이 바꿔치기할 자리. 구역 스위치가 어느 쪽이든 듣도록 옛 모듈과 새 모듈을 함께 바꾼다."""

from __future__ import annotations

import datetime
from typing import Any, Callable

import pytest

from foms.api.production import orders as old_orders
from foms.areas.production_base.service import floor_alarm as new_floor_alarm
from foms.areas.production_base.service import complete_order as new_complete_order
from foms.areas.production_base.service import order_write_helpers, rework_sheets, uncomplete_pick
from foms.areas.production_base.service import start_run as new_start_run
from foms.areas.production_steps.queries import orders as new_orders
from foms.areas.production_steps.routes import order_request
from foms.areas.production_steps.service import rework as new_rework
from foms.services.production import floor_alarm as old_floor_alarm


def patch_floor_alarm(monkeypatch: pytest.MonkeyPatch, name: str, value: Any) -> None:
    """현장 알람 모듈의 ``name`` 을 ``value`` 로 바꾼다."""
    for module in (old_floor_alarm, new_floor_alarm):
        monkeypatch.setattr(module, name, value)


def patch_lock_order_row(monkeypatch: pytest.MonkeyPatch, value: Any) -> None:
    """제작 시작과 수정 제작이 주문을 잠그며 읽는 함수를 ``value`` 로 바꾼다."""
    for module in (old_orders, order_request):
        monkeypatch.setattr(module, "lock_order_row", value)


def patch_clock(monkeypatch: pytest.MonkeyPatch, now: Callable[[], datetime.datetime]) -> None:
    """새 제작 단계 코드가 단계 시각과 기록에 쓰는 시계를 ``now`` 로 바꾼다."""
    for module in (new_orders, new_rework, new_start_run, new_complete_order, order_write_helpers,
                   uncomplete_pick, rework_sheets):
        monkeypatch.setattr(module, "now_utc_naive", now)
