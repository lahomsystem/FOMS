"""협력사 거래명세서 금액 계산(설계서 docs/specs/2026-11-03-partner-statement_SPEC.md §4 · §8) — 순수 함수.

자 수 반올림 경계(12.33 → 12.3 · 9.33 → 9.3 · 12.35 → 12.4 · 3,000 → 10.0) · 복합 폭 · 구간 경계(900 · 901) ·
넘친 만큼(1000 → 1번, 1001 → 2번) · 원 단위 · 공급가액 + 세액 = 합계 · 기본 포함(빈칸 · 0원은 줄 없이 비고,
값이 생기면 줄) · 커스텀(금액 빈 줄) · 못 찾은 줄. 단가는 모두 가짜 값이다(저장소 공개).
"""
from __future__ import annotations

import copy

import pytest

from foms.services.partners.statement_edits import _carry_edits, _set_price
from foms.services.partners.statement_calc import apply_width_minus, calc_item, line_width, parse_mm, summarize, width_qty


def _item(key, name, price, **meta):
    base = {"key": key, "name_col": 0, "price_col": 1, "role": "option", "unit": "개", "kind": "count",
            "cond": {}, "partner_label": "", "pick_names": [name], "for_products": [], "pickable": True}
    base.update(meta)
    return {"cells": [name, price], "items": [base]}


SHEET = {"schema": 1, "brand": "test", "seq": 20, "retired": [], "categories": [
    {"id": "c0", "side": "left", "title": "기본 제품 가격", "headers": ["제품명", "자당 단가"], "types": ["text", "price"],
     "layout": {}, "rows": [
         _item("r1", "슬라이딩", 100000, role="product", kind="ja", unit="자"),
         _item("r2", "주방 (1m 당)", 500000, role="product", kind="meter", unit="m"),
         _item("r3", "파우더장 (600 이하)", 300000, role="product", kind="band",
               cond={"dim": "width", "max": 600, "group": "파우더장"}),
         _item("r4", "파우더장 (900 이하)", 400000, role="product", kind="band",
               cond={"dim": "width", "min": 601, "max": 900, "group": "파우더장", "over_key": "r9"}),
         _item("r5", "서랍장 (3단)", 250000, role="product", kind="fixed"),
     ]},
    {"id": "c1", "side": "left", "title": "제품 추가 옵션", "headers": ["품목", "추가 금액"], "types": ["text", "price"],
     "layout": {}, "rows": [
         _item("r6", "내부서랍 1단 (대)", 40000),
         _item("r7", "측면 EP 마감 (폭 300mm 이하)", 30000, kind="band",
               cond={"dim": "depth", "max": 300, "group": "EP"}),
         _item("r8", "측면 EP 마감 (폭 301~800mm)", 60000, kind="band",
               cond={"dim": "depth", "min": 301, "max": 800, "group": "EP"}),
         _item("r9", "넓이 추가 (100mm 당)", 100000, kind="over", cond={"per": 100}),
         _item("r10", "깊이 줄임", ""),
         _item("r11", "TYPE A", 0, pickable=False),
         _item("r12", "피닉스바", 15000),
     ]},
]}


def _calc(width="3700", depth="620", base_key="r1", lines=(), customs=(), internal="", sheet=SHEET, spec_rows=None):
    item = {"uid": "u-1", "title": "슬라이딩", "base_key": base_key, "internal": internal,
            "spec_rows": spec_rows if spec_rows is not None else [{"width": width, "depth": depth, "height": "2290"}],
            "lines": list(lines), "customs": list(customs)}
    return calc_item(sheet, item)


@pytest.mark.parametrize("width, qty, amount", [
    ("3700", "12.3", 1230000),   # 12.333 → 12.3
    ("2800", "9.3", 930000),     # 9.333 → 9.3 (사람이 9.4 로 쓰던 것 — 결정 3)
    ("3705", "12.4", 1240000),   # 12.35 → 12.4 (0.5 는 위로)
    ("3000", "10.0", 1000000),
    ("5700(2402+1864+1434)", "19.0", 1900000),  # 복합 폭은 괄호 앞 값
])
def test_ja_quantity_rounds_half_up_at_one_decimal(width, qty, amount):
    group = _calc(width=width)
    line = group["lines"][0]
    assert (line["key"], line["unit"], line["qty"], line["amount"]) == ("r1", "자", qty, amount)
    assert group["needs"] == []


def test_parse_mm_shapes():
    assert parse_mm("5700(2402+1864+1434)") == 5700
    assert parse_mm("2400+1200") == 3600
    assert parse_mm("2,400") == 2400
    assert parse_mm("") is None and parse_mm("상담") is None and parse_mm(None) is None


def test_each_spec_row_is_its_own_base_line():
    group = _calc(spec_rows=[{"width": "2400"}, {"width": "1800"}])
    assert [(line["qty"], line["amount"]) for line in group["lines"]] == [("8.0", 800000), ("6.0", 600000)]
    assert group["subtotal"] == 1400000


def test_meter_quantity_uses_same_rounding():
    line = _calc(width="2450", base_key="r2")["lines"][0]
    assert (line["unit"], line["qty"], line["amount"]) == ("m", "2.5", 1250000)


@pytest.mark.parametrize("width, key, extra", [
    ("600", "r3", None), ("601", "r4", None), ("900", "r4", None),
    ("1000", "r4", ("r9", "1", 100000)), ("1001", "r4", ("r9", "2", 200000)),
])
def test_band_picks_row_by_width_and_adds_over_lines(width, key, extra):
    group = _calc(width=width, base_key="r3")  # 묶음 어느 줄을 골라도 가로로 다시 고른다
    assert group["lines"][0]["key"] == key
    over = [(line["key"], line["qty"], line["amount"]) for line in group["lines"][1:]]
    assert over == ([extra] if extra else [])


def test_band_over_without_link_is_a_need_not_a_guess():
    sheet = copy.deepcopy(SHEET)
    sheet["categories"][0]["rows"][3]["items"][0]["cond"].pop("over_key")
    group = _calc(width="1000", base_key="r3", sheet=sheet)
    assert [line["key"] for line in group["lines"]] == ["r4"]
    assert any("100mm" in need for need in group["needs"])


def test_option_lines_count_and_ep_band_by_depth():
    group = _calc(depth="620", lines=[{"key": "r6", "qty": 2, "memo": "2번 통"}, {"key": "r7", "qty": 1, "memo": "왼쪽"},
                                      {"key": "r12", "qty": 3}])
    rows = [(line["key"], line["qty"], line["amount"], line["spec"]) for line in group["lines"][1:]]
    assert rows == [("r6", "2", 80000, "2번 통"), ("r8", "1", 60000, "왼쪽"), ("r12", "3", 45000, "")]
    assert group["subtotal"] == 1230000 + 80000 + 60000 + 45000


def test_included_rows_make_no_line_but_a_note_until_they_get_a_price():
    group = _calc(internal="A A J", lines=[{"key": "r10", "qty": 1}, {"key": "r11", "qty": 1}])
    assert [line["key"] for line in group["lines"]] == ["r1"]
    assert group["lines"][0]["note"] == "내부 A A J 포함 · 깊이 줄임 포함 · TYPE A 포함"
    priced = copy.deepcopy(SHEET)
    priced["categories"][1]["rows"][4]["cells"][1] = 20000  # 다음 판에서 값이 생기면 줄이 된다
    group = _calc(lines=[{"key": "r10", "qty": 2}], sheet=priced)
    assert [(line["key"], line["amount"]) for line in group["lines"]] == [("r1", 1230000), ("r10", 40000)]


def test_undecided_internal_text_is_not_a_note():
    assert _calc(internal="상담")["notes"] == []


def test_custom_is_an_empty_amount_line_and_summary_is_incomplete():
    group = _calc(customs=[{"text": "하부 300 띄움 시공"}])
    custom = group["lines"][-1]
    assert (custom["source"], custom["amount"], custom["unit_price"]) == ("custom", None, None)
    assert summarize([group])["complete"] is False
    custom["amount"] = 230000
    assert summarize([group])["complete"] is True


def test_product_not_in_list_is_a_custom_product_line_and_unknown_option_a_need():
    # 목록에 없는 제품(설계서 2026-11-04-partner-product-tree §2.3): 경고 대신 금액 빈 커스텀 제품 줄 — CS 가 금액을 넣는다.
    group = _calc(base_key=None, lines=[{"key": "r99", "qty": 1}])
    product = group["lines"][0]
    assert (product["name"], product["source"], product["amount"], product["unit"], product["spec"]) == (
        "슬라이딩", "custom", None, "식", "3700*620*2290")
    assert product["note"] == "목록에 없는 제품" and len(group["needs"]) == 1  # 모르는 옵션만 남는다
    assert summarize([group])["complete"] is False
    priced = _calc(base_key=None)
    priced["lines"][0]["amount"] = 1500000
    assert summarize([priced])["complete"] is True  # 금액을 넣으면 다 찬다(대조군)
    blank = calc_item(SHEET, {"uid": "u-2", "title": "  ", "base_key": None, "spec_rows": [{}], "lines": [], "customs": []})
    assert blank["lines"] == [] and blank["needs"] == ["품목: 제품명이 단가표 줄과 이어져 있지 않습니다"]


def test_retired_row_still_prices_old_selection():
    sheet = copy.deepcopy(SHEET)
    sheet["retired"] = [{"key": "r50", "name": "옛 옵션", "price": 10000, "kind": "count", "unit": "개", "cond": {},
                         "pickable": False}]
    group = _calc(lines=[{"key": "r50", "qty": 2}], sheet=sheet)
    assert (group["lines"][-1]["name"], group["lines"][-1]["amount"]) == ("옛 옵션", 20000)


@pytest.mark.parametrize("total, supply, vat", [(1934500, 1758636, 175864), (100000, 90909, 9091), (0, 0, 0), (11, 10, 1)])
def test_supply_and_vat_add_up_to_total(total, supply, vat):
    group = {"lines": [{"amount": total}], "needs": []}
    summary = summarize([group])
    assert (summary["total"], summary["supply"], summary["vat"]) == (total, supply, vat)
    assert summary["supply"] + summary["vat"] == summary["total"]


# ── 가로에서 폭 빼기(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §3.1 · §3.2) ──────────
def test_width_qty_minus_text_and_rounding_edge():
    qty, basis = width_qty(300, 1, 3420, 680, "스타일러 5벌")
    assert (str(qty), basis) == ("9.1", "가로 3,420 − 680(스타일러 5벌) = 2,740 ÷ 300 = 9.13 → 9.1")
    assert width_qty(300, 1, 3420, 680)[1] == "가로 3,420 − 680 = 2,740 ÷ 300 = 9.13 → 9.1"  # 이유가 없으면 괄호도 없다
    assert width_qty(300, 1, 3420)[1] == "가로 3,420 ÷ 300 = 11.40 → 11.4"  # 빼지 않으면 예전 글 그대로
    assert str(width_qty(300, 1, 4000, 295)[0]) == "12.4"  # 계산 가로 3,705 → 12.35 → 12.4(0.5 는 위로)


def test_base_lines_carry_width_and_row_and_spec_is_untouched():
    group = _calc(spec_rows=[{"width": "3420", "depth": "640", "height": "2405"}, {"width": "1800"}])
    assert [(l["spec"], l["width"], l["row"]) for l in group["lines"]] == [("3420*640*2405", 3420, 0), ("1800", 1800, 1)]
    assert group["lines"][0]["basis"] == "가로 3,420 ÷ 300 = 11.40 → 11.4"  # 빼지 않은 줄의 글은 그대로
    meter = _calc(width="2450", base_key="r2")["lines"][0]
    assert (meter["width"], meter["row"], line_width(meter)) == (2450, 0, None)  # m 줄은 가로 고치기 대상이 아니다


def test_line_width_new_field_old_basis_and_non_ja_lines():
    line = _calc(width="3420")["lines"][0]
    assert line_width(line) == 3420
    old = {k: v for k, v in line.items() if k not in ("width", "row")}
    assert line_width(old) == 3420  # 옛 줄은 근거 글 맨 앞 "가로 3,420 ÷ 300" 에서 읽는다
    assert line_width({**old, "basis": "고른 옵션"}) is None
    band = _calc(width="601", base_key="r3")["lines"][0]
    assert line_width(band) is None and line_width(_calc(customs=[{"text": "선반"}])["lines"][-1]) is None
    assert line_width(_calc(lines=[{"key": "r12", "qty": 1}])["lines"][1]) is None


def test_apply_width_minus_edited_price_zero_restores_and_band_is_control():
    line = _calc(width="3420")["lines"][0]
    before = copy.deepcopy(line)
    apply_width_minus(line, 680, "  스타일러   5벌 ", {"ja_decimals": 1})
    assert (line["qty"], line["amount"], line["width_minus"], line["width_reason"]) == ("9.1", 910000, 680, "스타일러 5벌")
    assert line["spec"] == before["spec"] and line["source"] == "auto"
    line.update(unit_price=90000, source="edited")  # 단가까지 고친 줄 — 금액 = 새 자수 × 고친 단가
    apply_width_minus(line, 680, "스타일러 5벌")
    assert (line["amount"], line["source"]) == (819000, "edited")
    apply_width_minus(line, 0, "무시됨")
    assert (line["qty"], line["basis"], "width_minus" in line, "width_reason" in line) == ("11.4", before["basis"], False, False)
    assert line["amount"] == 1026000
    with pytest.raises(ValueError):
        apply_width_minus(line, 3420, "")  # 도면 가로 이상
    with pytest.raises(ValueError):
        apply_width_minus(_calc(width="601", base_key="r3")["lines"][0], 100, "")  # 크기 구간 줄은 그대로(대조군)


def test_apply_width_minus_uses_rules_decimals_and_reason_limit():
    line = _calc(width="3420")["lines"][0]
    apply_width_minus(line, 680, "가" * 60, {"ja_decimals": 2})
    assert line["qty"] == "9.13" and len(line["width_reason"]) == 40


def _carried(old_rows, new_rows, old_edit):
    old = _calc(spec_rows=old_rows)
    old["item_uid"] = "u1"
    old_edit(old["lines"])
    fresh = _calc(spec_rows=new_rows)
    fresh["item_uid"] = "u1"
    lost = _carry_edits([fresh], [old])
    return [(l["spec"], l.get("width_minus"), l["qty"], l["unit_price"], l["source"]) for l in fresh["lines"]], lost


def test_recalc_pairs_original_line_first_when_spec_rows_are_inserted_or_reordered():
    def edit(lines):
        apply_width_minus(lines[0], 680, "스타일러 5벌")
        _set_price(lines[0], 90000, "협의")  # 가로도 단가도 고친 줄 — 둘이 같은 줄로 가야 한다
    old_rows = [{"width": "3420"}, {"width": "1800"}]
    inserted, lost = _carried(old_rows, [{"width": "2000"}, {"width": "3420"}, {"width": "1800"}], edit)
    assert inserted == [("2000", None, "6.7", 100000, "auto"), ("3420", 680, "9.1", 90000, "edited"),
                        ("1800", None, "6.0", 100000, "auto")] and lost == []
    swapped, lost = _carried(old_rows, [{"width": "1800"}, {"width": "3420"}], edit)
    assert swapped == [("1800", None, "6.0", 100000, "auto"), ("3420", 680, "9.1", 90000, "edited")] and lost == []


def test_recalc_loose_pair_only_for_leftover_lines_and_says_it_moved():
    def edit(lines):
        apply_width_minus(lines[0], 680, "스타일러")
    # 가로만 바뀐 줄(남은 줄 하나뿐) → 옮겨 붙이고 알린다
    moved, lost = _carried([{"width": "3420"}, {"width": "1800"}], [{"width": "3500"}, {"width": "1800"}], edit)
    assert moved[0][:3] == ("3500", 680, "9.4") and moved[1][1] is None
    assert lost == ["슬라이딩 3420: 가로 −680(스타일러) 그대로 3500 줄에 옮겨 붙였습니다"]
    # 원래 있던 줄(1800)은 느슨한 짝 후보가 아니다 — 3420 줄이 없어지면 뺀 폭은 풀리고, 1800 줄에 붙지 않는다(대조군)
    gone, lost = _carried([{"width": "3420"}, {"width": "1800"}], [{"width": "1800"}], edit)
    assert gone[0][:3] == ("1800", None, "6.0") and lost == ["슬라이딩 3420: 가로 −680(스타일러)"]


def test_recalc_lists_only_edited_lines_when_same_spec_lines_are_unmatched():
    def edit(lines):
        _set_price(lines[1], 80000, "협의")  # 규격 글이 같은 두 줄 중 뒤 줄만 고쳤다
    same = [{"width": "3420"}, {"width": "3420"}]
    kept, lost = _carried(same, same, edit)
    assert [k[3:] for k in kept] == [(100000, "auto"), (80000, "edited")] and lost == []  # 고친 줄 번호대로 붙는다
    gone, lost = _carried(same, [{"width": "2000"}], edit)
    assert lost == ["슬라이딩 3420: 고친 단가 80,000원"]  # 고치지 않은 앞 줄은 싣지 않는다
