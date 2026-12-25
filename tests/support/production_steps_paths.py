"""제작 단계 시험이 바꿔치기할 자리. 구역 스위치가 어느 쪽이든 듣도록 옛 모듈과 새 모듈을 함께 바꾼다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.api.production import orders as old_orders
from foms.areas.production_base.service import floor_alarm as new_floor_alarm
from foms.areas.production_steps.routes import order_request
from foms.services.production import floor_alarm as old_floor_alarm


def patch_floor_alarm(monkeypatch: pytest.MonkeyPatch, name: str, value: Any) -> None:
    """현장 알람 모듈의 ``name`` 을 ``value`` 로 바꾼다."""
    for module in (old_floor_alarm, new_floor_alarm):
        monkeypatch.setattr(module, name, value)


def patch_lock_order_row(monkeypatch: pytest.MonkeyPatch, value: Any) -> None:
    """제작 시작과 수정 제작이 주문을 잠그며 읽는 함수를 ``value`` 로 바꾼다."""
    for module in (old_orders, order_request):
        monkeypatch.setattr(module, "lock_order_row", value)
