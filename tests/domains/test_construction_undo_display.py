"""시공 처리를 취소한 뒤 화면에 보이는 단계. 옛 코드와 새 코드를 한 번씩 본다."""

from __future__ import annotations

from types import ModuleType, SimpleNamespace

import pytest

from foms.areas.construction_work.schemas.undo import LABELS as NEW_LABELS
from foms.areas.order_rules.service import board_state, item_construction_view as new_view
from foms.services.construction.undo import FAIL, LABELS, START, VISIT
from foms.services.orders import board_state_display, item_construction_view as old_view

BEGIN, CLOSE, FAILED = "시공 시작", "부분 시공 끝 (홈바장) — 남은 시공 1/6", "시공 불가 (단계 그대로) → 현장 문제: 자재 부족"
ONE_DAY = [{"uid": "a", "product_name": "붙박이장"}]
TWO_DAYS = [{"uid": "a", "product_name": "홈바장"}, {"uid": "b", "product_name": "냉장고장", "construction_date": "2027-01-06"}]


@pytest.fixture(params=[(board_state_display, old_view), (board_state, new_view)], ids=["old", "new"])
def code(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, ModuleType]:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    return request.param


def _doc(items: list[dict], *notes: str) -> dict:
    return {"items": items, "schedule": {"construction": {"date": "2026-12-28"}},
            "workflow": {"stage": "CONSTRUCTION", "history": [{"stage": "CONSTRUCTION", "note": note} for note in notes]}}


@pytest.mark.parametrize(("items", "notes", "shown"), [
    (ONE_DAY, (BEGIN,), "시공중"),
    (ONE_DAY, (BEGIN, LABELS[START]), "시공대기"),
    (ONE_DAY, (BEGIN, LABELS[START], BEGIN), "시공중"),
    (TWO_DAYS, (BEGIN, CLOSE), "시공대기"),
    (TWO_DAYS, (BEGIN, CLOSE, BEGIN), "시공중"),
    (TWO_DAYS, (BEGIN, CLOSE, BEGIN, LABELS[START]), "시공대기"),
    (TWO_DAYS, (BEGIN, CLOSE, LABELS[VISIT]), "시공중"),
    (TWO_DAYS, (BEGIN, FAILED), "시공대기"),
    (TWO_DAYS, (BEGIN, FAILED, LABELS[FAIL]), "시공중"),
    (TWO_DAYS, (LABELS[START], BEGIN), "시공중"),
])
def test_the_stage_after_an_undo(code: tuple[ModuleType, ModuleType], items: list[dict], notes: tuple[str, ...], shown: str) -> None:
    stages, view = code
    doc = _doc(items, *notes)
    order = SimpleNamespace(structured_data=doc, erp_stage_code="CONSTRUCTION", status="CONSTRUCTION", is_erp_beta=True)
    assert stages.construction_display_stage(order, doc) == shown
    assert view.visit_open(doc) is (shown == "시공중")


def test_the_screens_know_every_undo_label() -> None:
    for view in (old_view, new_view):
        assert view._START_UNDONE_NOTE == LABELS[START] == NEW_LABELS[START]
        assert view._CLOSE_UNDONE_NOTES == {LABELS[VISIT], LABELS[FAIL]} == {NEW_LABELS[VISIT], NEW_LABELS[FAIL]}
