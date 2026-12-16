"""밤 자동 넘김 — 공장이 하는 중인 주문은 건너뛴다(2026-12-16).

:func:`foms.services.production.auto_advance.skip_reason` 판정만 DB 없이 본다(넘기기 전체는 PG 레인
``tests/postgres/test_auto_advance_production_pg.py``). 기록이 하나도 없는 주문 · 빈 칸만 만들어 둔 주문 · 되돌려 미정이 된
카드만 있는 주문은 그대로 넘기고, 공정 칸이나 카드를 쓰다 만 주문만 ``production_in_progress`` 다.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.services.production.auto_advance import WAIT_FACTORY_ENV, skip_reason
from tests.support.production_steps_seed import inspected_steps


@pytest.fixture(autouse=True)
def _wait_on(monkeypatch):
    monkeypatch.setenv(WAIT_FACTORY_ENV, "1")  # 이 파일은 규칙을 켠 채로 본다(처음 값은 꺼짐)


def _order(production: dict | None = None) -> SimpleNamespace:
    sd = {"workflow": {"stage": "PRODUCTION"}}
    if production is not None:
        sd["production"] = production
    return SimpleNamespace(status="PRODUCTION", deleted_at=None, structured_data=sd, as_axis_status=None,
                           is_erp_order=True, erp_stage_code="PRODUCTION")


def _mark(part: str, state: str) -> SimpleNamespace:
    return SimpleNamespace(part=part, state=state, drawing_key="@order")


def _blank_steps() -> list[dict]:
    return [{**step, "done": False, "at": None, "by_name": None} for step in inspected_steps()]


def test_no_record_advances():
    assert skip_reason(_order()) is None
    assert skip_reason(_order({"steps": _blank_steps()})) is None          # 만들어만 둔 빈 칸 = 기록 없음
    assert skip_reason(_order(), [_mark("cut", "NONE")]) is None           # 되돌려 미정이 된 카드 = 기록 없음


def test_finished_record_advances():
    assert skip_reason(_order({"steps": inspected_steps()})) is None
    marks = [_mark(part, "DONE") for part in ("cut", "assemble", "inspect")]
    assert skip_reason(_order(), marks) is None


def test_started_but_not_finished_skips():
    assert skip_reason(_order({"steps": inspected_steps(upto="cut")})) == "production_in_progress"
    assert skip_reason(_order(), [_mark("cut", "NEED")]) == "production_in_progress"


def test_other_reasons_still_win():
    hold = _order({"steps": inspected_steps(upto="cut"), "hold": {"active": True, "reason": "x"}})
    assert skip_reason(hold) == "on_hold"
    assert skip_reason(None) == "gone"


def test_switch_off_advances_started_orders(monkeypatch):
    """스위치 꺼짐(처음 값) — 쓰다 만 주문도 날짜만 보고 넘긴다(2026-12-17). 다른 까닭은 그대로 이긴다."""
    monkeypatch.delenv(WAIT_FACTORY_ENV, raising=False)
    assert skip_reason(_order({"steps": inspected_steps(upto="cut")})) is None
    assert skip_reason(_order(), [_mark("cut", "NEED")]) is None
    hold = _order({"steps": inspected_steps(upto="cut"), "hold": {"active": True, "reason": "x"}})
    assert skip_reason(hold) == "on_hold"
    monkeypatch.setenv(WAIT_FACTORY_ENV, "0")
    assert skip_reason(_order(), [_mark("cut", "NEED")]) is None
