"""설치 시공비 순수 계산 시험(설계서 §5.7.1 · §5.7.2 · §5.7.3 · §5.10 이름 나누기).

단가는 모두 꾸민 숫자다(저장소 공개 — 실제 단가표 숫자를 두지 않는다). 운임 규칙 처음 값(80km · 3만 · 1만)은 설계서 §4 에
공개로 적힌 규칙이다.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

import pytest

from foms.services.installer_pay.classify import find_category
from foms.services.installer_pay.days import (
    KIND_FILL,
    KIND_FREIGHT,
    REASON_FILL_HELD,
    REASON_FREIGHT_HELD,
    REASON_NO_DISTANCE,
    REASON_NO_TAX_TYPE,
    TAX_NONE,
    TAX_VAT_10,
    TAX_WITHHOLD_3_3,
    DayOverride,
    Extra,
    compute_days,
    person_totals,
    tax_breakdown,
    usable_distance_m,
)
from foms.services.installer_pay.freight import freight_for_km, freight_for_meters
from foms.services.installer_pay.lines import (
    REASON_AS_CHECK,
    REASON_AS_NAME_ON_MAIN,
    REASON_NAME_SPLIT_FAILED,
    REASON_NO_CATEGORY,
    REASON_NO_WORKER,
    REASON_ORPHAN_OVERRIDE,
    REASON_UNKNOWN_NAME,
    REASON_ZERO_UNITS,
    AsConfirm,
    Dismissal,
    ItemIn,
    LineOverride,
    OrderIn,
    Roster,
    build_lines,
    order_from_structured,
    to_fraction,
)
from foms.services.installer_pay.names import names_for_item, split_name

M = "2026-12"
D = "2026-12-03"

CONFIG = {
    "category_rules": [
        {"contains": "철거", "category": "시공비 아님"},
        {"contains": "붙박이", "category": "붙박이장"},
        {"contains": "하프", "category": "하프장"},
    ],
    "price_versions": [{
        "effective_date": "2026-01-01",
        "rates": {"붙박이장": 10_000, "하프장": 12_000},
        "extras": [
            {"key": "ladder", "label": "사다리차", "unit_price": 5_000},
            {"key": "etc", "label": "기타", "free_amount": True},
        ],
        "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 7_000}],
    }],
    "workers": [
        {"name": "김일", "aliases": ["김하나"], "tax_type": TAX_WITHHOLD_3_3},
        {"name": "이이", "aliases": [], "tax_type": TAX_VAT_10},
        {"name": "박삼", "aliases": [], "tax_type": TAX_NONE},
    ],
}

ROSTER = Roster(
    names=("김일", "이이", "박삼", "최사"),
    separate={"외주팀": "outsource", "협력사": "partner"},
    as_technicians=("최에이",),
    aliases={"김하나": "김일"},
)


@dataclass
class Calc:
    lines: object
    days: list
    day_checks: list
    people: list


def calc(orders, *, config=CONFIG, month=M, roster=ROSTER, overrides=(), dismissals=(), as_confirms=(),
         distances=None, manual_km=None, day_overrides=(), extras=(), adjustments=None) -> Calc:
    orders = list(orders)
    lines = build_lines(month, orders, roster=roster, config=config, overrides=overrides, dismissals=dismissals,
                        as_confirms=as_confirms)
    if distances is None:
        distances = {o.order_id: 10_000 for o in orders}   # 10km — 운임 0원
    days, checks = compute_days(lines, config=config, distances_m=distances, manual_km=manual_km,
                                day_overrides=day_overrides, extras=extras)
    people = person_totals(lines, days, workers=config.get("workers", ()), adjustments=adjustments)
    return Calc(lines, days, checks, people)


def it(ref, units, workers=("김일",), *, name="붙박이장", dates=(D,), **kw) -> ItemIn:
    return ItemIn(ref=ref, name=name, dates=tuple(dates), units=units, workers=tuple(workers), **kw)


def od(order_id, *items, **kw) -> OrderIn:
    return OrderIn(order_id=order_id, items=tuple(items), **kw)


def day_of(c: Calc, worker, day=D):
    return next(x for x in c.days if x.worker == worker and x.day == day)


def person(c: Calc, worker):
    return next(p for p in c.people if p.worker == worker)


def lines_of(c: Calc, worker=None):
    return [ln for ln in c.lines.product_lines if worker is None or ln.worker == worker]


def _load_app_or_skip():
    """출고 화면 함수 · 영업 수수료 셈은 앱을 먼저 읽어야 순환 import 가 안 난다."""
    try:
        import app  # noqa: F401
    except Exception as exc:  # pragma: no cover - 환경 탓
        pytest.skip(f"앱을 읽지 못해 대조 시험을 건너뜀: {exc}")


# ── §5.7.1 운임 ─────────────────────────────────────────
@pytest.mark.parametrize("meters, km, won", [
    (79_400, 79, 0),
    (79_499, 79, 0),
    (79_500, 80, 30_000),
    (85_000, 85, 30_000),
    (85_499, 85, 30_000),
    (85_500, 86, 40_000),
    (85_600, 86, 40_000),
    (86_000, 86, 40_000),
    (95_000, 95, 40_000),
    (96_000, 96, 50_000),
    (150_000, 150, 100_000),
    (200_000, 200, 150_000),
    (84_500, 85, 30_000),   # 파이썬 round() 면 84
])
def test_freight_boundaries(meters, km, won):
    assert freight_for_meters(meters) == (km, won)


def test_freight_rule_numbers_come_from_settings():
    assert freight_for_km(75) == 0
    assert freight_for_km(75, {"free_km": 70}) == 30_000
    assert freight_for_km(100, {"step_pay": 5_000}) == 40_000
    assert freight_for_km(100, {"base": 11_111}) == 31_111


# ── §5.7.2 줄과 하루 계산 ───────────────────────────────
def test_three_way_share_keeps_fraction_and_sums_close():
    c = calc([od(1, it("a", 10, ("김일", "이이", "박삼")))])
    lines = lines_of(c)
    assert len(lines) == 3
    assert all(ln.share == Fraction(10, 3) for ln in lines)
    amounts = [ln.amount for ln in lines]
    assert all(a > 0 for a in amounts)
    assert abs(sum(amounts) - 100_000) <= 2
    assert sum(ln.units for ln in lines) == 10


def test_shares_match_shipment_item_shares():
    _load_app_or_skip()
    from foms.services.shipment.item_workers import item_shares

    per_item = [["김일", "이이", "박삼"], ["김일", "외주팀"], ["이이"]]
    units = [10.0, 4.5, 2.4]
    c = calc([od(1, *(it(str(i), u, w) for i, (u, w) in enumerate(zip(units, per_item))))])
    mine: dict[str, Fraction] = {}
    for ln in lines_of(c):
        mine[ln.worker] = mine.get(ln.worker, Fraction(0)) + ln.units
    theirs = dict(item_shares(units, per_item, {"외주팀": "outsource"}))
    assert set(mine) == set(theirs)
    for name, value in theirs.items():
        assert float(mine[name]) == pytest.approx(value)


def test_units_equal_shipment_value_and_quantity_not_multiplied():
    _load_app_or_skip()
    from foms.services.erp_template_filters import item_spec_w300_value

    raw = {"product_name": "붙박이장", "spec_width": "2400", "quantity": 2, "construction_date": D}
    order = order_from_structured(1, {"items": [raw]}, units_of=item_spec_w300_value,
                                  workers_of=lambda item: (["김일"], True))
    line = lines_of(calc([order]))[0]
    assert line.item_units == to_fraction(item_spec_w300_value(raw))
    assert line.item_units == 8


@pytest.mark.parametrize("units, fill", [(4.9, 1_000), (5.0, None), (4.95, 500)])
def test_day_fill_compares_unrounded_units(units, fill):
    c = calc([od(1, it("a", units))])
    day = day_of(c, "김일")
    assert day.fill == fill
    if units == 4.95:
        assert day.units_display == Decimal("5.0")


def test_two_items_make_4_9():
    c = calc([od(1, it("a", 2.4), it("b", 2.5))])
    day = day_of(c, "김일")
    assert day.units == Fraction(49, 10)
    assert day.fill == 1_000


def test_fraction_shares_add_to_exact_five():
    workers = ("김일", "이이", "박삼")
    c = calc([od(1, it("a", 5, workers), it("b", 5, workers), it("c", 5, workers))])
    for name in workers:
        day = day_of(c, name)
        assert day.units == 5
        assert day.fill is None and day.fill_auto is None


def test_joint_job_below_five_fills_both():
    c = calc([od(1, it("a", 8, ("김일", "이이")))])
    for name in ("김일", "이이"):
        day = day_of(c, name)
        assert day.units == 4
        assert day.product_amount == 40_000
        assert day.fill == 10_000


def test_override_units_removes_fill_amount_only_keeps_it():
    c = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", units=6)])
    line = lines_of(c)[0]
    assert (line.units, line.amount, line.auto_amount) == (6, 60_000, 40_000)
    assert day_of(c, "김일").fill is None

    c = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", amount=55_555)])
    line = lines_of(c)[0]
    assert (line.units, line.amount, line.auto_amount) == (4, 55_555, 40_000)
    assert day_of(c, "김일").fill == 13_889   # 55,555 × 1 ÷ 4 = 13,888.75


def test_outsource_mixes():
    orders = [
        od(1, it("a", 4, ("김일",)), it("b", 3, ("외주팀",))),           # ㉠
        od(2, it("a", 5, ("외주팀",))),                                   # ㉡ 우리 이름 없음 — 먼 곳이어도 빠짐
        od(3, it("c", 6, ("김일", "외주팀"))),                            # ㉢
        od(4, it("d", 6, ("이이", "협력사"))),                            # ㉣
    ]
    c = calc(orders, distances={1: 10_000, 2: 150_000, 3: 10_000, 4: 10_000})
    refs = {(ln.order_id, ln.item_ref) for ln in lines_of(c)}
    assert refs == {(1, "a"), (3, "c"), (4, "d")}
    by_ref = {(ln.order_id, ln.item_ref): ln for ln in lines_of(c)}
    assert not by_ref[(1, "a")].with_outsource
    assert by_ref[(3, "c")].share == 6 and by_ref[(3, "c")].with_outsource
    assert by_ref[(4, "d")].share == 6 and by_ref[(4, "d")].with_outsource
    day = day_of(c, "김일")
    assert day.sites == (1, 3)
    assert day.far_km == 10 and day.freight == 0


def test_freight_once_per_day_farthest_and_both_workers():
    orders = [od(1, it("a", 2)), od(2, it("b", 2)), od(3, it("c", 2, ("김일", "이이")))]
    c = calc(orders, distances={1: 30_000, 2: 90_000, 3: 120_000})
    day = day_of(c, "김일")
    assert day.far_km == 120 and day.freight == 70_000
    assert day_of(c, "이이").freight == 70_000
    assert person(c, "김일").freight == 70_000
    assert person(c, "이이").freight == 70_000


def test_unknown_distance_holds_freight_until_manual_km():
    orders = [od(1, it("a", 5)), od(2, it("b", 5))]
    c = calc(orders, distances={1: 30_000, 2: None})
    day = day_of(c, "김일")
    assert day.freight is None and day.freight_held == REASON_NO_DISTANCE
    assert any(ch.reason == REASON_NO_DISTANCE for ch in c.day_checks)
    p = person(c, "김일")
    assert p.freight == 0 and REASON_NO_DISTANCE in p.checks

    c = calc(orders, distances={1: 30_000, 2: None}, manual_km={2: 100})
    day = day_of(c, "김일")
    assert (day.far_km, day.freight, day.freight_held) == (100, 50_000, None)


def test_old_address_distance_is_not_used():
    assert usable_distance_m(current_hash="new", stored_hash="old", geocode_status="pending",
                             remembered_m=50_000) is None
    assert usable_distance_m(current_hash="same", stored_hash="same", geocode_status="pending",
                             remembered_m=50_000) is None
    assert usable_distance_m(current_hash="same", stored_hash="same", geocode_status="success",
                             remembered_m=50_000) == 50_000
    meters = usable_distance_m(current_hash="new", stored_hash="old", geocode_status="pending", remembered_m=50_000)
    c = calc([od(1, it("a", 5))], distances={1: meters})
    assert day_of(c, "김일").freight_held == REASON_NO_DISTANCE


@pytest.mark.parametrize("status", ["CANCELLED", "CANCELED", "cancelled"])
def test_cancelled_order_has_no_lines(status):
    c = calc([od(1, it("a", 5), status=status)])
    assert not c.lines.product_lines and not c.days


def test_as_status_order_keeps_main_lines():
    c = calc([od(1, it("a", 5), status="AS_RECEIVED")])
    assert [ln.countable for ln in lines_of(c)] == [True]


def test_order_from_structured_inherits_dates_and_skips_cancelled_items():
    sd = {
        "schedule": {"construction": {"date": "2026-12-05"}},
        "items": [
            {"product_name": "붙박이장 A", "u": 5},
            {"product_name": "붙박이장 B", "u": 5, "construction_date": "2026-12-07"},
            {"product_name": "붙박이장 C", "u": 5, "cancel": {"at": "2026-12-01"}},
        ],
    }
    order = order_from_structured(1, sd, units_of=lambda item: item["u"], workers_of=lambda item: (["김일"], True))
    c = calc([order])
    assert sorted((ln.item_name, ln.day) for ln in lines_of(c)) == [
        ("붙박이장 A", "2026-12-05"), ("붙박이장 B", "2026-12-07")]


def test_two_day_job_counts_on_last_day_front_day_freight_only():
    c = calc([od(1, it("a", 4, dates=("2026-12-01", "2026-12-02")))], distances={1: 120_000})
    front = day_of(c, "김일", "2026-12-01")
    assert (front.units, front.has_product, front.fill, front.freight) == (0, False, None, 70_000)
    last = day_of(c, "김일", "2026-12-02")
    assert (last.units, last.product_amount, last.fill, last.freight) == (4, 40_000, 10_000, 70_000)
    assert [ln.day for ln in lines_of(c)] == ["2026-12-02"]


def test_two_day_job_across_month_boundary():
    orders = [od(1, it("a", 4, dates=("2026-11-30", "2026-12-01")))]
    nov = calc(orders, month="2026-11", distances={1: 120_000})
    assert not nov.lines.product_lines
    front = day_of(nov, "김일", "2026-11-30")
    assert (front.freight, front.fill) == (70_000, None)
    dec = calc(orders, month="2026-12", distances={1: 120_000})
    assert [ln.day for ln in lines_of(dec)] == ["2026-12-01"]
    assert [d.day for d in dec.days] == ["2026-12-01"]


def test_category_rules_order_space_case_and_missing():
    rules = [{"contains": "장", "category": "하프장"}, {"contains": "붙박이장", "category": "붙박이장"}]
    assert find_category("붙박이장", rules) == "하프장"
    assert find_category("몰딩 여닫이", [{"contains": "몰딩여닫이", "category": "X"}]) == "X"
    assert find_category("TV 선반", [{"contains": "tv", "category": "Y"}]) == "Y"
    assert find_category("액자", rules) is None
    c = calc([od(1, it("a", 5), it("b", 1, name="액자"))])
    missing = next(ln for ln in lines_of(c) if ln.item_ref == "b")
    assert REASON_NO_CATEGORY in missing.checks and missing.amount is None
    assert person(c, "김일").construction == 50_000


def test_price_version_switches_on_effective_date():
    config = dict(CONFIG, price_versions=[
        {"effective_date": "2026-12-01", "rates": {"붙박이장": 10_000}},
        {"effective_date": "2026-12-15", "rates": {"붙박이장": 12_345}},
    ])
    c = calc([od(1, it("a", 5, dates=("2026-12-14",)), it("b", 5, dates=("2026-12-15",)))], config=config)
    amounts = {ln.day: ln.amount for ln in lines_of(c)}
    assert amounts == {"2026-12-14": 50_000, "2026-12-15": 61_725}


def test_average_rate_fill_independent_of_item_order():
    a = it("a", 3, name="하프장")
    b = it("b", 1, name="붙박이장")
    for items in ((a, b), (b, a)):
        day = day_of(calc([od(1, *items)]), "김일")
        assert day.product_amount == 46_000
        assert day.fill == 11_500          # 46,000 × (5 − 4) ÷ 4


def test_regional_flag_is_display_only():
    c = calc([od(1, it("a", 5), regional_days=frozenset({D}))])
    line = lines_of(c)[0]
    assert line.regional and line.amount == 50_000


def test_done_flag_does_not_change_amount():
    c = calc([od(1, it("a", 5, done=True), it("b", 5, done=False))])
    done = {ln.item_ref: (ln.done, ln.amount) for ln in lines_of(c)}
    assert done == {"a": (True, 50_000), "b": (False, 50_000)}


def test_alias_merges_into_one_person():
    c = calc([od(1, it("a", 5, ("김하나",))), od(2, it("b", 5, ("김일",)))])
    assert {ln.worker for ln in lines_of(c)} == {"김일"}
    p = person(c, "김일")
    assert p.construction == 100_000 and p.tax_type == TAX_WITHHOLD_3_3


# ── AS 방문 줄 ─────────────────────────────────────────
AS_DAY = "2026-12-10"


def _as_order(**kw):
    base = dict(status="AS_RECEIVED", as_visit_date=AS_DAY, as_workers=("김일", "이이"))
    base.update(kw)
    return od(9, **base)


def test_as_visit_lines_are_zero_and_checked_until_confirmed():
    c = calc([_as_order()], distances={9: 120_000})
    assert [(ln.worker, ln.amount, ln.checks) for ln in c.lines.as_lines] == [
        ("김일", 0, (REASON_AS_CHECK,)), ("이이", 0, (REASON_AS_CHECK,))]
    day = day_of(c, "김일", AS_DAY)
    assert day.freight is None and day.freight_held == REASON_FREIGHT_HELD
    assert REASON_AS_CHECK in person(c, "김일").checks


def test_as_confirm_by_item_or_amount_not_split():
    confirms = [AsConfirm(AS_DAY, 9, "김일", "김일", as_item_key="as_basic"),
                AsConfirm(AS_DAY, 9, "이이", "이이", amount=8_000)]
    c = calc([_as_order()], as_confirms=confirms, distances={9: 120_000})
    assert [(ln.worker, ln.amount, ln.confirmed) for ln in c.lines.as_lines] == [
        ("김일", 7_000, True), ("이이", 8_000, True)]
    day = day_of(c, "김일", AS_DAY)
    assert (day.has_product, day.fill, day.freight) == (False, None, 70_000)
    assert person(c, "김일").construction == 7_000


def test_confirmed_as_line_survives_cleared_visit_date():
    confirms = [AsConfirm(AS_DAY, 9, "김일", "김일", amount=8_000)]
    c = calc([_as_order(as_visit_date=None)], as_confirms=confirms, distances={9: 10_000})
    assert [(ln.worker, ln.amount) for ln in c.lines.as_lines] == [("김일", 8_000)]


def test_as_order_without_workers_gets_one_blank_line():
    c = calc([_as_order(as_workers=())])
    assert [(ln.worker, ln.checks) for ln in c.lines.as_lines] == [("", (REASON_AS_CHECK,))]


def test_as_technician_name_on_main_job_is_checked():
    c = calc([od(1, it("a", 5, ("최에이",)), status="AS")])
    assert REASON_AS_NAME_ON_MAIN in lines_of(c)[0].checks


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
