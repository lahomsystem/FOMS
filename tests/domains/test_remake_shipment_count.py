"""출고 대시보드 왼쪽 날짜별 건수 — 재시공 재방문 날(일정 줄 ``remake_visit``)도 센다(설계서 2026-12-16-remake-one-item §출고).

표는 재방문 날에 '재시공 방문' 줄을 그리는데 날짜 단추 건수가 시공일만 세어 어긋났다. 같은 주문이 시공일과 재방문이
같은 날이면 한 번만 센다. 스위치가 꺼지면 재방문 줄이 있어도 지금과 똑같다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import remake_state as rs
from foms.services.shipment_read_model import compute_shipment_panel_aggregates
from models import OrderScheduleDate
from tests.domains.test_schedule_row_kind_surfaces import (  # noqa: F401 — _reset_cache 는 fixture
    _d,
    _loaded,
    _order,
    _reset_cache,
)


def _visit(order_id: int, day: str) -> None:
    db_session.add(OrderScheduleDate(order_id=order_id, kind="remake_visit", date=day, source="beta_schedule"))
    db_session.commit()


def _counts(*ids: int) -> dict:
    today = get_today_kst()
    agg = compute_shipment_panel_aggregates(_loaded(*ids), today, today + datetime.timedelta(days=14), {})
    return agg["construction_counts"]


def _seed() -> tuple[int, int]:
    same_day = _order("가짜재방문같은날", stage="CONSTRUCTION", cons=_d(2))
    _visit(same_day, _d(2))
    other_day = _order("가짜재방문다른날", stage="CONSTRUCTION", cons=_d(1))
    _visit(other_day, _d(4))
    return same_day, other_day


def test_remake_visit_day_is_counted(app, monkeypatch) -> None:
    monkeypatch.setenv(rs.FLAG, "true")
    ids = _seed()
    assert _counts(*ids) == {_d(1): 1, _d(2): 1, _d(4): 1}  # 같은 날은 한 번만, 재방문만 있는 날도 센다


def test_switch_off_is_exactly_as_before(app, monkeypatch) -> None:
    monkeypatch.setenv(rs.FLAG, "false")
    ids = _seed()
    assert _counts(*ids) == {_d(1): 1, _d(2): 1}


@pytest.mark.parametrize("flag", ["true", "false"])
def test_order_without_remake_visit_is_unchanged(app, monkeypatch, flag) -> None:
    monkeypatch.setenv(rs.FLAG, flag)
    plain = _order("가짜재방문없음", stage="CONSTRUCTION", cons=_d(3))
    assert _counts(plain) == {_d(3): 1}
