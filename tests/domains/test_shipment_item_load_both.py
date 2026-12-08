"""제품별 상차지 '두 곳(12)' — 저장 · 읽기 · 되돌림 · 양쪽 셈 · 제품 수 한 번 · 잘못된 값 거절(서버 뼈대).

순수 함수(``foms/services/shipment/item_load.py`` · ``day_load.py``)만 본다 — DB 없음. 이름 · uid 는 지어낸 값이다.
되돌리면 실패: 12 를 못 받음 · 12 가 1·2 한쪽으로만 셈 · 제품 수가 두 번 셈 · 12 에서 만든 공장으로 돌아와도 열쇠 · 도장이 남음 ·
today_load_plan 이 12 에서 KeyError · 3 · 21 이 조용히 지나감.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.services.shipment.day_load import day_places_refs, day_summary
from foms.services.shipment.item_load import (
    LOAD_BOTH,
    UnknownItemError,
    apply_item_load,
    day_load_summary,
    item_load_lines,
    load_chain_moves,
    load_places,
    places_of_load,
    resolve_item_load,
    today_load_plan,
)

UA, UB, UC = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))


def _sd(**shipment) -> dict:
    """제품 셋(UA · UB · UC) — 묶인 도면이 없으니 만든 공장은 모두 1공장."""
    return {
        "items": [{"uid": u, "product_name": n, "spec_width": "2400"}
                  for u, n in ((UA, "가짜아일랜드"), (UB, "가짜화장대"), (UC, "가짜신발장"))],
        "shipment": dict(shipment),
    }


def _order(sd: dict, name: str = "가짜고객", **extra) -> SimpleNamespace:
    return SimpleNamespace(structured_data=sd, customer_name=name, status="CONSTRUCTION", erp_stage_code="CONSTRUCTION", **extra)


def test_places_of_load_unpacks_values() -> None:
    assert LOAD_BOTH == 12
    assert places_of_load(1) == [1]
    assert places_of_load(2) == [2]
    assert places_of_load(12) == [1, 2]
    assert places_of_load("12") == [1, 2]
    assert places_of_load(3) == [] and places_of_load(None) == [] and places_of_load(21) == []


def test_save_and_read_both() -> None:
    order = _order(_sd())
    moved = apply_item_load(order, {UA: 12}, "가짜담당")
    assert moved == {UA: (1, 12)}
    assert order.structured_data["shipment"]["item_load"] == {UA: 12}
    assert order.structured_data["shipment"]["load_changed"]["items"] == {UA: [1, 12]}
    assert resolve_item_load(order) == {UA: 12, UB: 1, UC: 1}
    line = {ln["ref"]: ln for ln in item_load_lines(order)}[UA]
    assert line["load"] == 12 and line["places"] == [1, 2] and line["made"] == 1
    assert {ln["ref"]: ln["places"] for ln in item_load_lines(order)}[UB] == [1]


def test_string_twelve_is_accepted() -> None:
    order = _order(_sd())
    assert apply_item_load(order, {UA: "12"}, "가짜담당") == {UA: (1, 12)}
    assert order.structured_data["shipment"]["item_load"] == {UA: 12}


def test_back_to_made_factory_clears_key_and_stamp() -> None:
    order = _order(_sd())
    apply_item_load(order, {UA: 12}, "가짜담당")
    moved = apply_item_load(order, {UA: 1}, "가짜담당")
    assert moved == {UA: (12, 1)}
    shipment = order.structured_data["shipment"]
    assert "item_load" not in shipment
    assert "load_changed" not in shipment  # 앞 1 = 뒤 1 이니 도장도 지운다
    assert resolve_item_load(order)[UA] == 1


def test_both_to_second_factory_keeps_key() -> None:
    order = _order(_sd())
    apply_item_load(order, {UA: 12}, "가짜담당")
    apply_item_load(order, {UA: 2}, "가짜담당")
    assert order.structured_data["shipment"]["item_load"] == {UA: 2}
    assert order.structured_data["shipment"]["load_changed"]["items"] == {UA: [1, 2]}


def test_same_twelve_again_changes_nothing() -> None:
    order = _order(_sd(item_load={UA: 12}))
    assert apply_item_load(order, {UA: 12}, "가짜담당") == {}


def test_load_places_counts_both_sides() -> None:
    assert load_places(_order(_sd(item_load={UA: 12}))) == [1, 2]
    only = _sd(item_load={UA: 12, UB: 2, UC: 2})  # 12 하나뿐이어도 양쪽
    only["items"] = only["items"][:1]
    assert load_places(_order(only)) == [1, 2]


def test_summary_counts_homes_both_sides_and_items_once() -> None:
    both = _order(_sd(item_load={UA: 12}))
    plain = _order(_sd())
    assert day_load_summary([both, plain]) == {"homes": 2, "items": 6, "one": 2, "two": 1, "both": 1}
    assert day_summary([both, plain]) == {"homes": 2, "items": 6, "one": 2, "two": 1, "both": 1}
    assert day_places_refs(both) == ([1, 2], [UA, UB, UC])


def test_today_load_plan_has_both_stops_without_key_error() -> None:
    plan = today_load_plan([_order(_sd(item_load={UA: 12}), name="가짜고객")])
    assert plan == [
        {"place": 1, "stops": [{"name": "가짜고객", "count": 3}]},  # 두 곳 제품도 1공장 들름에 든다
        {"place": 2, "stops": [{"name": "가짜고객", "count": 1}]},
    ]


def test_chain_moves_reports_twelve() -> None:
    order = _order(_sd())
    apply_item_load(order, {UA: 12}, "가짜담당")
    assert load_chain_moves(order) == {UA: (1, 12)}


@pytest.mark.parametrize("bad", [3, 21, 0, "21", True, 12.5])
def test_bad_values_are_refused_and_nothing_changes(bad) -> None:
    order = _order(_sd())
    before = repr(order.structured_data)
    with pytest.raises(ValueError) as err:
        apply_item_load(order, {UA: bad}, "가짜담당")
    assert "두 곳" in str(err.value)
    assert repr(order.structured_data) == before


def test_unknown_item_still_refused_with_twelve() -> None:
    with pytest.raises(UnknownItemError):
        apply_item_load(_order(_sd()), {"없는-uid": 12}, "가짜담당")
