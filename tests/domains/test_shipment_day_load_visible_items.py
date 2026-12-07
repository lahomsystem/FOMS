"""상차지는 그 줄(그 날짜)에 보이는 품목만 센다 — 시공일이 나뉜 주문에서 "전부 여기서" 가 다른 날 제품을 건드리지 않는다.

되돌리면 실패: load_refs · load_places · 하루치 요약이 주문의 살아 있는 품목 전체로 센다. 이름은 지어낸 값이다.
"""
from __future__ import annotations

from types import SimpleNamespace

from foms.services.shipment.day_load import day_places_refs, day_summary
from foms.services.shipment_dashboard_display import enrich_shipment_rows
from foms.services.shipment_dashboard_helpers import visible_items_for_dates

D1, D2 = "2026-12-08", "2026-12-09"


def _order(split: bool):
    items = [
        {"product_name": "붙박이장", "spec_width": "2400", "construction_date": D1 if split else ""},
        {"product_name": "아일랜드", "spec_width": "1800", "construction_date": D2 if split else ""},
    ]
    sd = {"items": items, "schedule": {"construction": {"date": D1}},
          "shipment": {"item_load": {"idx:1": 2}}, "workflow": {"stage": "CONSTRUCTION"}}
    return SimpleNamespace(id=1, customer_name="가짜고객", structured_data=sd, erp_construction_date=D1,
                           is_erp_order=True, scheduled_date=D1, status="CONSTRUCTION", erp_stage_code="CONSTRUCTION")


def _row(order, day):
    row = SimpleNamespace(**vars(order))
    row.shipment_visible_items = visible_items_for_dates(order, target_date=day)
    enrich_shipment_rows([row])
    return row


def test_split_order_counts_only_that_days_items():
    order = _order(True)
    r1, r2 = _row(order, D1), _row(order, D2)
    assert r1.load_refs == ["idx:0"] and r1.load_places == [1]
    assert r2.load_refs == ["idx:1"] and r2.load_places == [2]
    assert day_summary([r1]) == {"homes": 1, "items": 1, "one": 1, "two": 0, "both": 0}
    assert day_summary([r2]) == {"homes": 1, "items": 1, "one": 0, "two": 1, "both": 0}


def test_single_day_order_unchanged():
    order = _order(False)
    row = _row(order, D1)
    assert row.load_refs == ["idx:0", "idx:1"] and row.load_places == [1, 2]
    assert day_places_refs(order) == ([1, 2], ["idx:0", "idx:1"])
    assert day_summary([row]) == {"homes": 1, "items": 2, "one": 1, "two": 1, "both": 1}
