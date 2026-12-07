"""포장 공장 묶음 · 시공 탭 상차 줄이 만든 공장 대신 고른 상차지(``shipment.item_load``)를 따른다(2026-12-07). 이름은 지어낸 값이다.

되돌리면 실패: 2공장 상차를 골라도 포장이 1공장 한 묶음 · 고른 제품의 도면 장이 만든 공장 묶음에 남음 · 안 옮긴 주문의 묶음이 바뀜 ·
시공 탭 상차 줄이 도면 장 수(만든 공장)로 셈.
"""
from __future__ import annotations

from foms.services.construction.tablet_first import _ship_cell
from foms.services.shipment import packing_factory as pf
from foms.services.shipment.load_line import load_split_by_item
from tests.domains.test_packing_factory_api import _sd


def _with_load(sd: dict, load: dict, stage: str = "CONSTRUCTION") -> dict:
    sd.setdefault("shipment", {})["item_load"] = load
    sd["workflow"] = {"stage": stage}
    return sd


class _Row:
    """상차 줄이 보는 것만 가진 주문 — AS 아님."""
    structured_data: dict = {}


def _sheet_factories(sd: dict) -> list[int]:
    return [f for _k, _e, f in pf.doc_line_keys(sd)]


def test_chosen_load_moves_sheet_lines_even_without_second_factory_sheet():
    plain = _sd(f2=())
    assert pf.is_factory_layout(plain) is False and _sheet_factories(plain) == [1] * 5
    sd = _with_load(_sd(f2=()), {"idx:1": 2})  # 화장대(도면 4 · 5)만 2공장에서 싣는다
    assert pf.is_factory_layout(sd) is True
    assert _sheet_factories(sd) == [1, 1, 1, 2, 2]
    groups = pf.factory_groups(sd)
    assert [(g["factory"], g["total"]) for g in groups] == [(1, 4), (2, 3)]  # 도면 3 + 철물 / 도면 2 + 철물
    assert [l["label"] for l in pf.factory_lines(sd) if l["factory"] == 2] == ["도면 4 화장대", "도면 5 화장대", "철물 · 기타"]


def test_no_drawing_sheet_keeps_item_list_even_if_second_load_chosen():
    """확정 도면이 없는 주문(스테이징 4283 꼴) — 2공장 상차를 골라도 포장은 지금 목록 그대로(제품 줄이 사라지지 않게, 사용자 2026-12-07)."""
    sd = _with_load(_sd(f2=()), {"idx:1": 2})
    sd["drawing_current_files"] = []
    sd.pop("drawing_wizard", None)
    assert pf.doc_line_keys(sd) == []
    assert pf.is_factory_layout(sd) is False


def test_choosing_first_factory_pulls_second_factory_sheets_back():
    sd = _with_load(_sd(f2=(3, 4)), {"idx:1": 1})  # 화장대 도면은 2공장에서 만들지만 1공장에서 싣는다
    assert pf.is_factory_layout(sd) is True
    assert _sheet_factories(sd) == [1] * 5
    assert [g["factory"] for g in pf.factory_groups(sd)] == [1]


def test_untouched_order_keeps_made_factory_groups():
    sd = _sd(f2=(3, 4))
    assert _sheet_factories(sd) == [1, 1, 1, 2, 2]
    assert [(g["factory"], g["total"]) for g in pf.factory_groups(sd)] == [(1, 4), (2, 3)]


def test_group_made_follows_factories_that_made_its_sheets_in_production():
    """화장대를 1공장에서 만들었고(2공장 장 없음) 2공장에서 싣는다 — 2공장 묶음의 제작 완료는 1공장 제작 완료를 따른다."""
    sd = _with_load(_sd(f2=()), {"idx:1": 2}, stage="PRODUCTION")
    assert [g["made"] for g in pf.factory_groups(sd)] == [False, False]
    keys = [e["key"] for _k, e, _f in pf.doc_line_keys(sd)]
    sd["production"] = {"factory_done": {"1": {"at": "2026-12-07T01:00:00+00:00", "keys": keys}}}
    assert [g["made"] for g in pf.factory_groups(sd)] == [True, True]


def test_loaded_stamp_survives_when_bundles_unchanged():
    """이미 찍은 상차 완료 도장 — 고른 상차지가 그대로면 그대로 산다, 묶음 열쇠가 달라지면 풀린다(다시 눌러야 함)."""
    sd = _with_load(_sd(f2=()), {"idx:1": 2})
    group = pf.factory_groups(sd)[0]
    packing = {"items": [{"key": l["key"], "checked": True, "at": "2026-12-07T01:00:00+00:00"} for l in group["lines"]],
               "layout": "factory",
               "factory_loaded": {"1": {"at": "2026-12-07T02:00:00+00:00", "by_name": "가짜", "keys": [l["key"] for l in group["lines"]]}}}
    sd["shipment"]["packing"] = packing
    assert pf.factory_groups(sd)[0]["loaded"] is not None
    sd["shipment"]["item_load"] = {}  # 상차지를 되돌리면 1공장 묶음에 도면이 늘어 새 줄이 온 것 → 풀림
    assert pf.factory_groups(sd)[0]["loaded"] is None


def test_construction_load_line_counts_items_by_chosen_place():
    sd = _with_load(_sd(f2=()), {"idx:1": 2})
    assert load_split_by_item(_Row(), sd)["text"] == "상차 1공장 1개 · 2공장 1개"
    assert load_split_by_item(_Row(), _sd(f2=())) is None  # 2공장이 안 나오면 지금 화면 그대로
    sd = _sd(f2=(3, 4))  # 안 옮겼으면 만든 공장대로
    assert load_split_by_item(_Row(), sd)["text"] == "상차 1공장 1개 · 2공장 1개"
    sd = _with_load(_sd(f2=(3, 4)), {"idx:1": 1})
    assert load_split_by_item(_Row(), sd)["text"] == "상차 1공장 2개"


def test_construction_load_line_tails_unfinished_place_in_production():
    sd = _with_load(_sd(f2=()), {"idx:1": 2}, stage="PRODUCTION")
    assert load_split_by_item(_Row(), sd)["text"] == "상차 1공장 1개(제작 중) · 2공장 1개(제작 중)"


def test_ship_cell_import_still_works():
    assert callable(_ship_cell)
