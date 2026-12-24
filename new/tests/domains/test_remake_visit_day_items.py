"""출고 그날 표의 재방문 줄은 다시 만들 장만 보인다 — 품목 · 제품 수 · 자수(설계서 2026-12-16-remake-one-item §출고).

재방문 줄(일정 kind ``remake_visit``)이 주문 품목 전부를 보이고 머리 합계가 "제품 2개"로 셌다. 나눠 시공 줄이 쓰는
'그날 품목' 고르기(``visible_items_for_dates``) 한 곳에서 회차의 장(``items``)으로 거른다 — 줄에 붙는 품목을 표 · KPI · 폰 카드가
같이 읽으므로 따로 고칠 곳이 없다. 스위치가 꺼지면 지금과 같다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders import remake_state as rs
from foms.services.shipment_dashboard_helpers import visible_items_for_dates, visible_spec_units
from models import Order
from tests.domains.test_remake_shipment_count import _visit
from tests.domains.test_schedule_row_kind_surfaces import (  # noqa: F401 — _reset_cache 는 fixture
    _cut,
    _d,
    _login,
    _order as _seed_order,
    _reset_cache,
)

TV = "11111111-1111-4111-8111-111111111111"
DRAWER = "22222222-2222-4222-8222-222222222222"
CONS_DAY = "2026-12-10"
VISIT_DAY = "2026-12-19"


def _order(*, items: list[dict], ref: str = DRAWER, visit: str = VISIT_DAY, status: str = "MADE"):
    sd = {
        "schedule": {"construction": {"date": CONS_DAY}},
        "items": items,
        "remake": {"current_cycle_id": "c1", "cycles": [{
            "cycle_id": "c1", "no": 1, "status": status, "visit": {"date": visit},
            "items": [{"uid": ref if not ref.startswith("idx:") else None, "ref": ref, "name": "서랍장", "spec": ""}],
        }]},
    }
    return SimpleNamespace(structured_data=sd, is_erp_order=True, scheduled_date=None)


def _two_items() -> list[dict]:
    return [{"uid": TV, "product_name": "거실장", "spec_width": "1800", "quantity": 1},
            {"uid": DRAWER, "product_name": "서랍장", "spec_width": "600", "quantity": 1}]


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _names(order, day: str) -> list[str]:
    return [i["product_name"] for i in visible_items_for_dates(order, target_date=day)]


def test_revisit_day_shows_only_remade_item() -> None:
    assert _names(_order(items=_two_items()), VISIT_DAY) == ["서랍장"]


def test_original_construction_day_still_shows_all_items() -> None:
    assert _names(_order(items=_two_items()), CONS_DAY) == ["거실장", "서랍장"]


def test_range_covering_only_visit_day_shows_only_remade_item() -> None:
    order = _order(items=_two_items())
    got = [i["product_name"] for i in visible_items_for_dates(order, date_from="2026-12-19", date_to="2026-12-20")]
    assert got == ["서랍장"]


def test_spec_units_count_only_remade_item() -> None:
    order = _order(items=_two_items())
    order.shipment_visible_items = visible_items_for_dates(order, target_date=VISIT_DAY)
    full = _order(items=_two_items())
    full.shipment_visible_items = visible_items_for_dates(full, target_date=CONS_DAY)
    assert 0 < visible_spec_units(order) < visible_spec_units(full)


def test_items_without_uid_are_matched_by_position() -> None:
    items = [{"product_name": "거실장", "spec_width": "1800"}, {"product_name": "서랍장", "spec_width": "600"}]
    assert _names(_order(items=items, ref="idx:1"), VISIT_DAY) == ["서랍장"]


def test_cancelled_remade_item_falls_back_to_all_items() -> None:
    items = _two_items()
    items[1]["cancel"] = {"at": "2026-12-18"}
    order = _order(items=items)
    assert _names(order, VISIT_DAY) == ["거실장"]


def test_closed_cycle_does_not_narrow() -> None:
    assert _names(_order(items=_two_items(), status="CLOSED"), VISIT_DAY) == ["거실장", "서랍장"]


def test_switch_off_is_exactly_as_before(monkeypatch) -> None:
    monkeypatch.setenv(rs.FLAG, "false")
    assert _names(_order(items=_two_items()), VISIT_DAY) == ["거실장", "서랍장"]


# ── 출고 PC 그날 표(실제 화면) ─────────────────────────────
def test_pc_day_table_revisit_row_lists_only_remade_item(app, client, monkeypatch) -> None:
    oid = _seed_order("가짜재방문표", stage="CONSTRUCTION", cons=_d(1))
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["items"] = [{"uid": TV, "product_name": "가짜거실장", "spec_width": "1800", "quantity": 1},
                   {"uid": DRAWER, "product_name": "가짜서랍장", "spec_width": "600", "quantity": 1}]
    sd["remake"] = {"current_cycle_id": "c1", "cycles": [{
        "cycle_id": "c1", "no": 1, "status": "MADE", "visit": {"date": _d(4)},
        "items": [{"uid": DRAWER, "ref": DRAWER, "name": "가짜서랍장", "spec": ""}]}]}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _visit(oid, _d(4))
    _login(client, monkeypatch)
    cons_day = client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)
    visit_day = client.get(f"/erp/shipment?date={_d(4)}").get_data(as_text=True)
    row = _cut(visit_day, f'<tr id="shipment-row-{oid}"', "</tr>")
    assert "가짜서랍장" in row and "가짜거실장" not in row and "재시공 방문" in row
    assert 'data-ls="items">1</span>' in visit_day  # 머리 합계도 다시 만들 장만 센다(제품 1개)
    original = _cut(cons_day, f'<tr id="shipment-row-{oid}"', "</tr>")
    assert "가짜서랍장" in original and "가짜거실장" in original  # 대조군 — 처음 시공 날은 그대로
    assert 'data-ls="items">2</span>' in cons_day
