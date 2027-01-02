"""도면 상세 화면의 주문 변경 이력 카드가 바뀐 칸 없이 글만 남은 이력도 옛 코드처럼 읽는지 본다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

import app as _app  # noqa: F401  (순환 import 를 앱이 먼저 푼다)
from foms.areas.drawing_detail.service import detail_order_change as new
from foms.web.drawing import workbench as old


def _event(**more: Any) -> dict[str, Any]:
    return {"action": "ERP_ORDER_CHANGED", **more}


@pytest.mark.parametrize("history", [
    [],
    [_event(note="  주소를 바꿨습니다  ")],
    [_event(note=None)],
    [_event()],
    [_event(note="먼저"), {"action": "TRANSFER"}, _event(note="나중")],
    [_event(changes=[], note="빈 목록"), _event(changes=None, note="없는 목록")],
    [_event(note=""), _event(note="둘째")],
])
def test_note_only_events(history: list[dict[str, Any]]) -> None:
    left, right = copy.deepcopy(history), copy.deepcopy(history)
    assert new._collect_order_change_events(right) == old._collect_order_change_events(left)
    assert right == left
