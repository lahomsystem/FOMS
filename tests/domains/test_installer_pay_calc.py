"""설치 시공비 순수 계산 시험(설계서 §5.7.1 · §5.7.2 · §5.7.3 · §5.10 이름 나누기).

단가는 모두 꾸민 숫자다(저장소 공개 — 실제 단가표 숫자를 두지 않는다). 운임 규칙 처음 값(80km · 3만 · 1만)은 설계서 §4 에
공개로 적힌 규칙이다.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from decimal import Decimal
from fractions import Fraction
from foms.services.installer_pay.classify import find_category
from foms.services.installer_pay.days import (
    REASON_FREIGHT_HELD,
    REASON_NO_DISTANCE,
    TAX_WITHHOLD_3_3,
    usable_distance_m,
)
from foms.services.installer_pay.freight import freight_for_km, freight_for_meters
from foms.services.installer_pay.lines import (
    REASON_AS_CHECK,
    REASON_AS_NAME_ON_MAIN,
    REASON_NO_CATEGORY,
    AsConfirm,
    LineOverride,
    order_from_structured,
    to_fraction,
)
from tests.domains._installer_pay_support import (
    AS_DAY,
    _as_order,
    D,
    CONFIG,
    calc,
    it,
    od,
    day_of,
    person,
    lines_of,
    _load_app_or_skip,
)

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
