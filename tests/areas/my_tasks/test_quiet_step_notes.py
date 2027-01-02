"""내 할 일 목록의 드문 갈래: 어긋난 문서와, 날수를 모르거나 확인이 덜 된 주문의 안내 글."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.my_tasks.service import step_notes
from foms.areas.my_tasks.service.gather import _tidy

NOW = datetime.datetime(2026, 12, 16, 10, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))


@pytest.mark.parametrize("doc", [None, "가짜", ["가짜"]])
def test_문서가_묶음_꼴이_아니면_빈_문서로_본다(doc: Any) -> None:
    assert _tidy(doc) == {}


def test_그리기_시작한_때를_모르면_날수를_빼고_적는다(monkeypatch) -> None:
    monkeypatch.setattr(step_notes, "drawing_start", lambda *_args: None)
    got = SimpleNamespace(orders={1: None}, now=NOW)
    assert step_notes._drawing(got, SimpleNamespace(id=1)) == "도면팀이 그리고 있습니다."


@pytest.mark.parametrize(("state", "days", "text"), [
    ("unsure", 2, "보냈는지 확인되지 않았습니다. 고객에게 먼저 확인해 주세요."),
    ("append", 2, "추가로 온 도면을 고객에게 아직 안 보냈습니다."),
    ("unsent", None, "고객에게 아직 안 보냈습니다."),
])
def test_고객_확인_단계의_드문_안내_글(state: str, days: int | None, text: str) -> None:
    assert step_notes._confirming({"state": state, "days": days}) == text
