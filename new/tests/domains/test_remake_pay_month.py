"""재시공 정산 — 달이 바뀌어도 재방문 줄이 재방문한 달 정산에 남는다(설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §정산).

11/28 에 처음 시공하고 12/03 에 재방문해 [시공 완료]로 닫은 건: 닫힌 뒤에도 12월 정산(화면 · 명세서 · 엑셀)에 재시공 줄과
운임이 있고, 11월에는 재시공 줄이 없다. 열린 때와 닫힌 뒤 12월 셈이 같아서, 마감한 달을 다시 셈해도 음수 조정이 안 생긴다.
닫힌 건의 날은 ``remake_done`` 일정 줄로 남고, 화면(폰 · 출고 · 태블릿)이 읽는 ``remake_visit`` 줄은 사라진다.
이름 · 주소 · 단가는 모두 꾸민 것.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from tests.support.crew_pay_paths import month_view as mv
from foms.services.orders import remake_state as rs
from models import Order, OrderScheduleDate
from tests.domains._installer_pay_support import CONFIG, ROSTER
from tests.domains.test_remake_shipment_pay_screen import _sheet, _statement

FIRST_DAY = "2026-11-28"
VISIT_DAY = "2026-12-03"
_FREIGHT = {"free_km": 10, "base": 100, "step_km": 5, "step_pay": 50, "round_up_km": 3}
SETTINGS = {**CONFIG, "price_versions": [{**v, "freight": _FREIGHT} for v in CONFIG["price_versions"]]}


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _reader(db, orders, origin_key):
    return {o.id: SimpleNamespace(meters=40_000) for o in orders}


def _order(status: str) -> Order:
    cycle = {"cycle_id": "c1", "no": 1, "status": status, "items": [{"name": "붙박이장 2번"}],
             "first_installers": {"day": FIRST_DAY, "workers": ["김일"]},
             "visit": {"date": VISIT_DAY, "workers": ["이이"]}, "pay": {"amount": 70_000}}
    sd = {"workflow": {"stage": "CONSTRUCTION"},
          "items": [{"uid": "a", "product_name": "붙박이장", "spec_width": "1200", "construction_date": FIRST_DAY}],
          "schedule": {"construction": {"date": FIRST_DAY}},
          "shipment": {"construction_date": FIRST_DAY, "construction_workers": ["김일"], "main_installers": ["김일"]},
          "remake": {"current_cycle_id": "c1", "cycles": [cycle]}}
    order = Order(received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="붙박이장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="CONSTRUCTION", structured_data=sd,
                  remake_status=status if status in rs.OPEN_STATUSES else None)
    db_session.add(order)
    db_session.flush()
    return order


def _set_status(order: Order, status: str) -> None:
    sd = copy.deepcopy(order.structured_data)
    sd["remake"]["cycles"][0]["status"] = status
    order.structured_data = sd
    order.remake_status = status if status in rs.OPEN_STATUSES else None
    flag_modified(order, "structured_data")
    db_session.flush()


def _rows(order: Order) -> set[tuple[str, str]]:
    return {(r.kind, r.date) for r in db_session.query(OrderScheduleDate).filter_by(order_id=order.id)
            if r.kind.startswith("remake")}


def _people(month: str) -> list[dict]:
    return mv._compute(db_session, month, settings=SETTINGS, roster=ROSTER, reader=_reader)[0]


def _remake(people: list[dict], order_id: int) -> list[tuple[str, str, int]]:
    return [(p["worker"], d["day"], r["amount"]) for p in people for d in p["days"]
            for r in d.get("remake_lines") or [] if r["order_id"] == order_id]


def _freight(people: list[dict], worker: str, day: str) -> int:
    p = next(p for p in people if p["worker"] == worker)
    return int(next(d for d in p["days"] if d["day"] == day).get("freight") or 0)


def test_schedule_row_kind_follows_open_or_closed(app):
    order = _order(rs.MADE)
    assert _rows(order) == {(rs.VISIT_KIND, VISIT_DAY)}
    _set_status(order, rs.CLOSED)
    assert _rows(order) == {(rs.DONE_KIND, VISIT_DAY)}    # 화면은 안 읽고 정산만 읽는다
    _set_status(order, rs.CANCELLED)
    assert _rows(order) == set()                           # 대조군: 취소한 건은 줄이 없다


def test_closed_remake_stays_in_visit_month_pay(app):
    order = _order(rs.MADE)
    before = _people("2026-12")
    _set_status(order, rs.CLOSED)
    after = _people("2026-12")
    assert _remake(after, order.id) == [("이이", VISIT_DAY, 70_000)]
    assert _freight(after, "이이", VISIT_DAY) > 0
    assert after == before                                 # 닫혀도 셈이 같다 — 다시 셈해도 음수 조정이 없다
    lee = next(p for p in after if p["worker"] == "이이")
    rows = _sheet(after, "이이")                           # 엑셀
    assert next(r for r in rows if r and r[0] == "재시공")[6] == 70_000.0
    assert any(r and r[0] == "운임" for r in rows)
    assert {"name": "재시공", "won": "70,000원"} in _statement(lee)["summary"]   # 명세서
    assert _remake(_people("2026-11"), order.id) == []     # 처음 시공한 달엔 재시공 줄이 없다
