"""지방 상차일 주문은 나눠 시공이 아니다(사장님 규칙 "지방은 무조건 상차일 기준" — Opus 검토 빈틈 5).

생산 화면 줄은 출고일 종류가 '시공'일 때만 날짜로 나누는데(``date_panes.date_fields``), 날짜 완료 API · 밤 넘김 · [제작 완료]
곁일 · 작업 시트는 ``date_groups(sd)`` 만 보아 지방 상차일 주문도 날짜별로 움직였다. 판정을 ``order_date_groups`` 하나로 모았다.

되돌리면 실패: 지방 상차일 주문에 날짜 완료 API 가 200 · 밤 넘김이 날짜 표시만 씀 · [제작 완료]가 남은 날 표시를 씀 · 시트에
날짜 단추가 보임. 음성 대조군 — 상차일이 첫 시공일보다 뒤인 지방 주문 · 지방 아닌 주문은 지금처럼 나눈다.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.production import auto_advance as aa
from foms.services.production.date_groups import date_groups, groups_for_kind, order_date_groups, split_groups
from foms.services.production.ship_dates import SHIP_BUILD, SHIP_LOAD
from models import Order
from tests.domains.test_auto_advance_production_split import _advance, _put, _sd_6385, _table, engine  # noqa: F401 - 픽스처
from tests.domains.test_production_date_done_api import D16, D17, _api, _done, people, split_order  # noqa: F401 - 픽스처
from tests.domains.test_production_date_split_sheet import _sheet
from tests.support.production_part_claim_seed import fresh, login

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


def _regional(seed, loading: str) -> None:
    order = db_session.get(Order, seed.id)
    order.is_regional = True
    order.shipping_scheduled_date = loading
    db_session.commit()


def _put_regional(box, sd, loading):
    order = _put(box, sd)
    order.is_regional = True
    order.shipping_scheduled_date = loading
    return order


# ---- 판정 한 곳 ------------------------------------------------------------------------------------
def test_regional_loading_order_is_one_lump():
    sd = _sd_6385()
    assert len(date_groups(sd)) == 2
    assert split_groups(sd, regional=True, loading_date="2026-12-15") == []      # 상차일이 첫 시공일 앞
    assert split_groups(sd, regional=True, loading_date="2026-12-16") == []      # 같은 날
    assert groups_for_kind(sd, SHIP_LOAD) == []
    order = SimpleNamespace(structured_data=sd, is_regional=True, shipping_scheduled_date="2026-12-14")
    assert order_date_groups(order) == []


def test_control_build_ship_orders_still_split():
    sd = _sd_6385()
    assert len(split_groups(sd, regional=True, loading_date="2026-12-17")) == 2   # 상차일이 첫 시공일보다 뒤 → 시공일 기준
    assert len(split_groups(sd, regional=True, loading_date="미정")) == 2
    assert len(split_groups(sd, regional=False, loading_date="2026-12-15")) == 2  # 지방 아님
    assert groups_for_kind(sd, SHIP_BUILD) == date_groups(sd)
    assert len(order_date_groups(SimpleNamespace(structured_data=sd))) == 2       # 칸이 없는 주문(가짜) = 지방 아님


# ---- 날짜 완료 API ----------------------------------------------------------------------------------
def test_date_done_api_refuses_regional_loading_order(client, people):
    seed = split_order()
    _regional(seed, "2026-12-15")
    _done(seed, (0, 1), people["insp"])
    login(client, people["insp"])
    res = _api(client, seed.id, D16)
    assert res.status_code == 409 and res.get_json()["data"]["code"] == "NOT_SPLIT"
    assert fresh(seed.id).erp_stage_code == "PRODUCTION"
    assert "date_done" not in (fresh(seed.id).structured_data.get("production") or {})


def test_date_done_api_control_regional_but_build_day(client, people):
    seed = split_order()
    _regional(seed, D17)  # 상차일이 첫 시공일보다 뒤 = 시공일 기준 → 지금처럼 나눔
    _done(seed, (0, 1), people["insp"])
    login(client, people["insp"])
    res = _api(client, seed.id, D16)
    assert res.status_code == 200 and res.get_json()["data"]["final"] is False


# ---- [제작 완료] 곁일 --------------------------------------------------------------------------------
def test_complete_does_not_write_date_marks_for_regional_loading_order(client, people):
    seed = split_order()
    _regional(seed, "2026-12-15")
    _done(seed, range(4), people["insp"])
    login(client, people["lead"])
    res = client.post(f"/api/orders/{seed.id}/production/complete", json={})
    assert res.status_code == 200, res.get_json()
    order = fresh(seed.id)
    assert order.erp_stage_code == "CONSTRUCTION"
    assert "date_done" not in (order.structured_data.get("production") or {})


def test_complete_control_split_order_still_writes_final_marks(client, people):
    seed = split_order()
    _done(seed, range(4), people["insp"])
    login(client, people["lead"])
    res = client.post(f"/api/orders/{seed.id}/production/complete", json={})
    assert res.status_code == 200, res.get_json()
    assert set((fresh(seed.id).structured_data.get("production") or {}).get("date_done") or {}) == {D16, D17}


# ---- 밤 넘김 ----------------------------------------------------------------------------------------
def test_night_advance_moves_regional_loading_order_whole(engine):  # noqa: F811
    order = _put_regional(engine, _sd_6385(), "2026-12-15")
    notes: list[str] = []
    assert _advance(engine, "2026-12-16", notes) == aa.ADVANCED   # 옛 길 — 주문 통째로 넘김
    assert notes == [] and _table(order) == {} and "transition" in engine.calls


def test_night_advance_control_build_day_order_marks_dates(engine):  # noqa: F811
    order = _put_regional(engine, _sd_6385(), "2026-12-17")
    assert _advance(engine, "2026-12-16") == aa.DATES_MARKED
    assert list(_table(order)) == ["2026-12-16"]


# ---- 작업 시트 --------------------------------------------------------------------------------------
def test_sheet_shows_plain_complete_for_regional_loading_order(client, people):
    seed = split_order()
    _regional(seed, "2026-12-15")
    login(client, people["admin"])
    html = _sheet(client, seed.id)
    assert "data-foms-sheet-date=" not in html
    assert 'data-tablet-sheet-action="production-complete"' in html


def test_sheet_control_split_order_keeps_date_buttons(client, people):
    seed = split_order()
    login(client, people["admin"])
    html = _sheet(client, seed.id)
    assert html.count("data-foms-sheet-date=") == 2
