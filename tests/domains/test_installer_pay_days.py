"""설치 시공비 하루 계산 · 추가 금액 · 지급 셈 · 이름 나누기 시험(설계서 §5.7.3 · §5.10). 공용 준비물은 ``_installer_pay_support.py``."""
from __future__ import annotations

import pytest

from foms.services.installer_pay.days import (
    KIND_FILL,
    KIND_FREIGHT,
    REASON_FILL_HELD,
    REASON_FREIGHT_HELD,
    REASON_NO_TAX_TYPE,
    TAX_NONE,
    TAX_VAT_10,
    TAX_WITHHOLD_3_3,
    DayOverride,
    Extra,
    tax_breakdown,
)
from foms.services.installer_pay.lines import (
    REASON_NAME_SPLIT_FAILED,
    REASON_NO_CATEGORY,
    REASON_NO_WORKER,
    REASON_ORPHAN_OVERRIDE,
    REASON_UNKNOWN_NAME,
    REASON_ZERO_UNITS,
    AsConfirm,
    Dismissal,
    LineOverride,
    Roster,
)
from foms.services.installer_pay.names import names_for_item, split_name
from tests.domains._installer_pay_support import (
    AS_DAY,
    CONFIG,
    _as_order,
    D,
    calc,
    it,
    od,
    day_of,
    person,
    lines_of,
    _load_app_or_skip,
)

# ── 하루 고침 · 추가 금액 ───────────────────────────────
def test_day_overrides_use_amount_and_keep_auto():
    ov = [DayOverride(D, "김일", KIND_FILL, 12_000), DayOverride(D, "김일", KIND_FREIGHT, 5_000)]
    c = calc([od(1, it("a", 4))], distances={1: 120_000}, day_overrides=ov)
    day = day_of(c, "김일")
    assert (day.fill, day.fill_auto, day.fill_overridden) == (12_000, 10_000, True)
    assert (day.freight, day.freight_auto, day.freight_overridden) == (5_000, 70_000, True)


def test_orphan_day_override_and_negative_values():
    c = calc([od(1, it("a", 5))], day_overrides=[DayOverride("2026-12-20", "김일", KIND_FILL, 1_000)])
    assert any(ch.reason == REASON_ORPHAN_OVERRIDE for ch in c.day_checks)
    with pytest.raises(ValueError):
        calc([od(1, it("a", 5))], extras=[Extra(D, "김일", amount=-1_000)])
    with pytest.raises(ValueError):
        calc([od(1, it("a", 5))], day_overrides=[DayOverride(D, "김일", KIND_FREIGHT, -1)])
    with pytest.raises(ValueError):
        calc([od(1, it("a", 5))], extras=[Extra(D, "김일", extra_key="없는항목")])


def test_extras_by_item_and_free_amount():
    extras = [Extra(D, "김일", 1, extra_key="ladder", qty=2), Extra(D, "김일", 1, extra_key="etc", amount=3_333)]
    c = calc([od(1, it("a", 5))], extras=extras)
    assert day_of(c, "김일").extras_total == 13_333
    assert person(c, "김일").extras == 13_333


# ── 지급 셈 ─────────────────────────────────────────────
def test_tax_breakdown_values():
    assert tax_breakdown(123_457, TAX_WITHHOLD_3_3) == {
        "gross": 123_457, "tax_income": 3_700, "tax_local": 370, "vat": 0, "net": 119_387}
    assert tax_breakdown(123_457, TAX_VAT_10) == {
        "gross": 123_457, "tax_income": 0, "tax_local": 0, "vat": 12_345, "net": 135_802}
    assert tax_breakdown(0, TAX_VAT_10)["net"] == 0
    with pytest.raises(ValueError):
        tax_breakdown(1_000, "WHAT")


def test_tax_matches_sales_commission():
    _load_app_or_skip()
    from foms.services.sales_commission.calc import tax_breakdown as sales_tax

    for gross in (-5, 0, 1, 9, 10, 333, 33_333, 123_457, 1_000_001, 9_876_543):
        for tax_type in (TAX_WITHHOLD_3_3, TAX_VAT_10, TAX_NONE):
            assert tax_breakdown(gross, tax_type) == sales_tax(gross, tax_type), (gross, tax_type)


def test_vat_applies_to_everything_paid():
    orders = [od(1, it("a", 4, ("이이",))), _as_order(as_workers=("이이",))]
    c = calc(orders, distances={1: 120_000, 9: 10_000},
             as_confirms=[AsConfirm(AS_DAY, 9, "이이", "이이", amount=7_000)],
             extras=[Extra(D, "이이", 1, extra_key="ladder", qty=2)],
             adjustments={"이이": -3_000})
    p = person(c, "이이")
    assert p.checks == []
    assert (p.construction, p.extras, p.freight, p.adjustment) == (57_000, 10_000, 70_000, -3_000)
    assert p.total == 134_000
    assert p.tax["vat"] == 13_400 and p.pay == 147_400


def test_withholding_person_pay():
    p = person(calc([od(1, it("a", 5))]), "김일")
    assert p.total == 50_000
    assert (p.tax["tax_income"], p.tax["tax_local"], p.pay) == (1_500, 150, 48_350)


# ── §5.7.3 확인 필요는 합계에서 빠진다 ────────────────────
def test_checks_are_left_out_of_totals():
    order = od(1,
               it("a", 4),
               it("b", 0.5, name="액자"),                # 분류를 못 찾음
               it("c", 5, ()),                          # 시공자 없음
               it("d", 0),                              # 자수 0
               it("e", 5, ("모르는분",)))               # 설정에 없는 이름
    c = calc([order], overrides=[LineOverride("2026-12-25", "김일", 1, "zz", amount=1)])
    reasons = {ch.reason for ch in c.lines.checks}
    assert {REASON_NO_WORKER, REASON_ZERO_UNITS, REASON_ORPHAN_OVERRIDE} <= reasons
    kim = person(c, "김일")
    assert kim.construction == 40_000                    # a 만. b 가 금액을 몰라 채움도 보류
    assert REASON_FILL_HELD in kim.checks and REASON_NO_CATEGORY in kim.checks
    stranger = person(c, "모르는분")
    assert stranger.construction == 0 and stranger.pay is None
    assert REASON_UNKNOWN_NAME in stranger.checks and REASON_NO_TAX_TYPE in stranger.checks
    assert day_of(c, "모르는분").freight_held == REASON_FREIGHT_HELD


def test_cost_item_without_worker_is_not_asked():
    """운임 · 배송비처럼 자수 없는 비용 품목은 시공자가 비어도 묻지 않는다. 같은 주문의 시공 품목 돈은 그대로다."""
    alone = calc([od(1, it("a", 5))])
    c = calc([od(1, it("a", 5), it("b", 0, (), name="운임"), it("c", 0, (), name="배송비"))])
    assert not c.lines.checks
    assert person(c, "김일").total == person(alone, "김일").total
    # 자수가 적힌 품목 · 시공 품목은 그대로 묻는다
    for item in (it("b", 3, (), name="붙박이장 철거"), it("b", 0, ())):
        assert [ch.reason for ch in calc([od(1, item)]).lines.checks] == [REASON_NO_WORKER]


def test_worker_without_tax_type_is_checked():
    p = person(calc([od(1, it("a", 5, ("최사",)))]), "최사")
    assert p.total == 50_000 and p.pay is None and REASON_NO_TAX_TYPE in p.checks


def test_dismissal_closes_and_reopens_when_item_changes():
    def run(units, name="붙박이장"):
        dismissal = Dismissal(D, 1, "c", REASON_NO_WORKER, "붙박이장", 5)
        return calc([od(1, it("c", units, (), name=name))], dismissals=[dismissal])

    assert not run(5).lines.checks
    assert [ch.reason for ch in run(6).lines.checks] == [REASON_NO_WORKER]
    assert [ch.reason for ch in run(5, name="붙박이장 큰 것").lines.checks] == [REASON_NO_WORKER]

    zero = calc([od(1, it("d", 0))], dismissals=[Dismissal(D, 1, "d", REASON_ZERO_UNITS, "붙박이장", 0)])
    assert not zero.lines.checks


def test_zero_unit_item_with_units_override_builds_line():
    c = calc([od(1, it("d", 0))], overrides=[LineOverride(D, "김일", 1, "d", units=3)])
    assert not c.lines.checks
    assert [(ln.units, ln.amount) for ln in lines_of(c)] == [(3, 30_000)]


# ── §5.10 붙여 쓴 이름 나누기 ────────────────────────────
NAMES = ["장동준", "김우일", "이교득", "고동일", "정창훈", "이기복", "최장규"]


def test_split_names_with_item_numbers():
    result = split_name("장동준(12)김우일(3)이교득(45)", NAMES)
    assert result.split and result.ok
    assert [(p.name, p.items) for p in result.parts] == [("장동준", (1, 2)), ("김우일", (3,)), ("이교득", (4, 5))]
    assert names_for_item(["장동준(12)김우일(3)이교득(45)"], 3, 5, NAMES).names == ("김우일",)
    assert names_for_item(["장동준(12)김우일(3)이교득(45)"], 5, 5, NAMES).names == ("이교득",)


def test_split_digits_without_brackets_and_plain_names():
    result = split_name("고동일145", NAMES)
    assert [(p.name, p.items) for p in result.parts] == [("고동일", (1, 4, 5))]
    assert names_for_item(["고동일145", "정창훈"], 2, 5, NAMES).names == ("정창훈",)
    assert names_for_item(["고동일145", "정창훈"], 4, 5, NAMES).names == ("고동일", "정창훈")
    plain = split_name("정창훈이기복최장규", NAMES)
    assert [(p.name, p.items) for p in plain.parts] == [("정창훈", ()), ("이기복", ()), ("최장규", ())]


def test_split_failures_and_no_split_cases():
    assert names_for_item(["고동일145"], 1, 3, NAMES).failed          # 품목이 셋뿐인데 4 · 5번
    leftover = split_name("정창훈x이기복", NAMES)
    assert leftover.leftover == "x" and not leftover.ok
    assert split_name("정창훈", NAMES).split is False
    stranger = split_name("홍길동", NAMES)
    assert stranger.split is False and [p.name for p in stranger.parts] == ["홍길동"]


def test_split_names_flow_into_lines():
    roster = Roster(names=tuple(NAMES))
    cell = ("장동준(12)김우일(3)이교득(45)",)
    c = calc([od(1, *(it(f"r{i}", 5, cell) for i in range(5)))], roster=roster)
    by_ref = {ln.item_ref: ln for ln in lines_of(c)}
    assert by_ref["r2"].worker == "김우일" and by_ref["r2"].share == 5
    assert by_ref["r2"].name_split and by_ref["r2"].name_sources == cell
    assert not by_ref["r2"].checks

    bad = calc([od(1, *(it(f"r{i}", 5, ("고동일145",)) for i in range(3)))], roster=roster)
    assert lines_of(bad) and all(REASON_NAME_SPLIT_FAILED in ln.checks for ln in lines_of(bad))


def test_tax_type_uses_same_name_rule_as_person_key():
    # 사람 열쇠(norm_name)와 지급 방식 찾기가 같은 규칙 — 가운데 띄어쓰기가 다르면 다른 이름이다.
    roster = Roster(names=("김 일",))
    workers = [{"name": "김일", "aliases": [], "tax_type": TAX_WITHHOLD_3_3}]
    p = person(calc([od(1, it("a", 5, ("김 일",)))], roster=roster,
                    config={**CONFIG, "workers": workers}), "김 일")
    assert p.tax_type is None and p.pay is None and REASON_NO_TAX_TYPE in p.checks
    workers = [{"name": "김일", "aliases": ["김 일"], "tax_type": TAX_WITHHOLD_3_3}]
    p = person(calc([od(1, it("a", 5, ("김 일",)))], roster=roster,
                    config={**CONFIG, "workers": workers}), "김 일")
    assert p.tax_type == TAX_WITHHOLD_3_3 and REASON_NO_TAX_TYPE not in p.checks
