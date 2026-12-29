"""현황판 주소 읽기와 주문 고르기가 옛 코드와 같은 답을 내는지.

주문 고르기는 만들어진 SQL 과 그 값을 글자 그대로 견준다. 무작위 자료는 씨앗을 고정해 늘 같은 것이 나온다.
"""

from __future__ import annotations

import datetime
import random
import re
from dataclasses import asdict
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlencode

import pytest
from flask import request

from db import db_session
from foms.areas.board.queries import orders as new_queries
from foms.areas.board.routes.history_link import (
    _history_more_link as new_history_link,
)
from foms.areas.board.schemas import filters as new_filters
from foms.areas.board.schemas.risk import RISK_KEYS
from foms.areas.board.service import orders as new_orders
from foms.areas.board.service import summary as new_summary
from foms.services.erp_policy import STAGE_SQL_FILTER_MAP, STAGES_REQUIRING_TEAM
from foms.services.orders import dashboard_control_tower as old_tower
from foms.services.orders import dashboard_filters as old_filters
from foms.services.orders import dashboard_read_model as old_orders
from foms.services.orders.glance_rules import business_window_dates
from foms.web.orders.dashboard import _history_more_link as old_history_link
from models import Order

NOW = datetime.datetime(2026, 6, 30, 3, 0)
TODAY = datetime.date(2026, 6, 30)
#: 끝난 지 60일을 재는 기준 시각. 부를 때마다 달라 날짜만 남긴다.
CLOCK = re.compile(r"datetime\.datetime\((\d+, \d+, \d+), [\d, ]+\)")

ALERTS = ("", "measurement_d4", "construction_d3", "production_d2", "drawing_overdue", "모름")
SORTS = ("latest", "schedule", "amount", "measure_date", "construction_date", "모름", " ")
STAGES = ("", "MEASURED", "모름", *STAGE_SQL_FILTER_MAP)
TEAMS = ("", "모름", *STAGES_REQUIRING_TEAM)
CHOICES: dict[str, tuple[str, ...]] = {
    "stage": STAGES,
    "urgent": ("", "1", "0"),
    "has_alert": ("", "1"),
    "alert_type": ALERTS,
    "q": ("", "가짜", " 010-0000 ", "가짜 문"),
    "search": ("", "옛이름"),
    "team": TEAMS,
    "sort": SORTS,
    "dir": ("", "asc", "DESC", "desc", "위로"),
    "today": ("", "1", "2"),
    "tower_mine": ("", "1", "0"),
    "mine": ("", "1", "0"),
    "date": ("", "2026-06-30", "20260701", "2026-13-40", "내일"),
    "field": ("", "measure", "construction", "as", "모름"),
    "risk": ("", "모름", *RISK_KEYS),
    "focus_order": ("", "12", "열둘"),
    "status": ("", "received", " ON_HOLD ", "RECHECK", "COMPLETED"),
    "partner_org": ("", "가짜협력사"),
    "hold": ("", "1", "0"),
}
PEOPLE = {
    "없음": None,
    "영업": SimpleNamespace(id=1, name="가짜영업", username="fake1", team="SALES", role="STAFF"),
    "시공": SimpleNamespace(id=2, name="가짜시공", username="fake2", team="CONSTRUCTION", role="STAFF"),
}


def _address(dice: random.Random, share: float) -> str:
    """칸마다 `share` 만큼의 가능성으로 값을 하나 골라 만든 주소."""
    chosen = {name: dice.choice(values) for name, values in CHOICES.items() if dice.random() < share}
    return "/erp/dashboard?" + urlencode(chosen)


def _sql(query: Any) -> tuple[str, str]:
    made = query.statement.compile()
    return str(made), CLOCK.sub(r"\1", repr(made.params))


@pytest.fixture()
def fixed_day(monkeypatch):
    monkeypatch.setattr(old_orders, "get_today_kst", lambda: TODAY)
    monkeypatch.setattr(new_orders, "get_today_kst", lambda: TODAY)
    monkeypatch.setattr(old_orders, "now_utc_naive", lambda: NOW)
    monkeypatch.setattr(new_queries, "now_utc_naive", lambda: NOW)
    monkeypatch.setattr(new_summary, "now_utc_naive", lambda: NOW)


@pytest.fixture(params=["0", "1"], ids=["보류꺼짐", "보류켜짐"])
def hold(request, monkeypatch) -> str:
    """주문 보류 스위치. 꺼져 있을 때도 켜져 있을 때도 두 코드가 같아야 한다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", request.param)
    return request.param


def test_same_values_are_read_from_the_address(app, hold: str) -> None:
    dice = random.Random(20261225)
    seen: set[str] = set()
    for _ in range(1500):
        address = _address(dice, 0.5)
        with app.test_request_context(address):
            old = asdict(old_filters.parse_orders_dashboard_filters(request))
            assert asdict(new_filters.parse_orders_dashboard_filters(request)) == old, address
        seen.update(name for name, value in old.items() if value and (name, value) not in (("sort", "latest"), ("sort_dir", "asc")))
    never = set() if hold == "1" else {"hold"}
    assert seen == set(old) - never, "값이 한 번도 채워지지 않은 칸이 있다"


@pytest.mark.parametrize("person", PEOPLE)
@pytest.mark.parametrize("is_admin", [False, True])
def test_same_orders_are_chosen(app, fixed_day, hold: str, person: str, is_admin: bool) -> None:
    dice = random.Random(f"{person}{is_admin}")
    for share in (0.12, 0.3, 0.7):
        for _ in range(40):
            address = _address(dice, share)
            with app.test_request_context(address):
                chosen = new_filters.parse_orders_dashboard_filters(request)
                old = old_orders.build_orders_dashboard_queries(db_session, PEOPLE[person], is_admin, chosen)
                new = new_orders.build_orders_dashboard_queries(db_session, PEOPLE[person], is_admin, chosen)
            assert _sql(new[0]) == _sql(old[0]), address
            assert _sql(new[1]) == _sql(old[1]), address
            assert new[2:] == old[2:] == (TODAY, TODAY.isoformat())


@pytest.mark.parametrize("name", ["stage", "alert_type", "team", "sort", "risk", "field", "status", "hold", "has_alert"])
def test_every_choice_picks_the_same_orders(app, fixed_day, hold: str, name: str) -> None:
    """고를 수 있는 값을 하나도 빼지 않고 하나씩 견준다."""
    for value in CHOICES[name]:
        for extra in ({}, {"dir": "desc", "date": "2026-07-01"}):
            with app.test_request_context("/erp/dashboard?" + urlencode({name: value, **extra})):
                chosen = new_filters.parse_orders_dashboard_filters(request)
                old = old_orders.build_orders_dashboard_queries(db_session, None, False, chosen)
                new = new_orders.build_orders_dashboard_queries(db_session, None, False, chosen)
            assert [_sql(q) for q in new[:2]] == [_sql(q) for q in old[:2]], (value, extra)


def _order(name: str, **columns: Any) -> Order:
    return Order(**{
        "received_date": "2026-06-01", "customer_name": name, "phone": "010-0000-0000", "address": "가짜시 1",
        "product": "가짜장", "status": "RECEIVED", "is_erp_order": True, "erp_stage_code": "RECEIVED",
        "structured_data": {"parties": {"customer": {"name": name}}}, **columns,
    })


def test_risk_orders_are_the_same_with_real_rows(app) -> None:
    """챙길 일로 들어온 목록은 주문 번호까지 읽어 견준다. 네 가지 모두 걸리는 주문이 있어야 한다."""
    long_ago = datetime.datetime(2026, 1, 1)
    # 쉬는 날에 돌려도 같도록 임박 기간 안의 일하는 날을 고른다.
    workday = business_window_dates(old_tower.get_today_kst(), max_business_days=3, window_days=10)[-1]
    stalled = _order("멈춘도면", erp_stage_code="DRAWING", erp_stage_updated_at=long_ago)
    soon = _order("곧시공", erp_construction_date=workday, structured_data={
        "schedule": {"construction": {"date": workday}}, "payments": {"balance": 500_000},
    })
    measured = _order("담당없음", erp_measurement_date=workday, structured_data={
        "schedule": {"measurement": {"date": workday}},
    })
    db_session.add_all([stalled, soon, measured])
    db_session.commit()
    found: dict[str, list[int]] = {}
    for risk in RISK_KEYS:
        with app.test_request_context(f"/erp/dashboard?risk={risk}"):
            chosen = new_filters.parse_orders_dashboard_filters(request)
            old = old_orders.build_orders_dashboard_queries(db_session, None, False, chosen)[0]
            new = new_orders.build_orders_dashboard_queries(db_session, None, False, chosen)[0]
        found[risk] = [order.id for order in new]
        assert found[risk] == [order.id for order in old]
    assert found["drawing_stalled"] == [stalled.id]
    assert found["construction_unready"] == [soon.id]
    assert found["measure_unassigned"] == [measured.id]


@pytest.mark.parametrize("address", [
    "/erp/dashboard?q=가짜찾기",
    "/erp/dashboard?q=가짜찾기&partner_org=가짜협력사",
    "/erp/dashboard?q=ㄱㅉ",
    "/erp/dashboard?q=없는글",
])
def test_same_link_to_history(app, address: str) -> None:
    old_done = datetime.datetime(2025, 1, 1)
    db_session.add_all([
        _order("가짜찾기", is_erp_order=False),
        _order("가짜찾기", status="COMPLETED", erp_stage_code="COMPLETED", created_at=old_done, erp_stage_updated_at=old_done),
        _order("가짜찾기"),
    ])
    db_session.commit()
    with app.test_request_context(address):
        words = request.args["q"]
        link = new_history_link(db_session, words)
        assert link == old_history_link(db_session, words, 1)
    if address.endswith("q=가짜찾기"):
        assert link is not None
        assert link["count"] >= 1
