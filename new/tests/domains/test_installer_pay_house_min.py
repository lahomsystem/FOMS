"""설치 시공비 — 최소 자수는 고객(주문) 한 집 단위(설계서 §5.1.2 '나', 2026-12-14 사장님).

사장님 원문: "한 고객 시공 사이즈가 5자(1500mm)가 안 되면 1500 최소로 계산 해야 돼" ·
"한 고객이 시공이 사이즈가 1200, 600 각 각 시공 하면, 5자가 넘기 때문에 1200, 600으로 시공비 계산".
옛 '기사님 하루 5자 채우기'를 바꿨다(질문 창 답 "고객 단위로 바꾸기"). 단가는 지어낸 값이다(저장소 공개).
"""
from __future__ import annotations

from fractions import Fraction

from foms.services.installer_pay.statements import add_filled_units
from tests.domains._installer_pay_support import calc, day_of, it, od
from tests.domains.test_installer_pay_sized import SIZED_CONFIG

D = "2026-12-01"   # 지원 모듈의 기본 날짜와 같다


def test_one_house_under_five_units_is_filled_to_five():
    c = calc([od(1, it("a", 4))])                               # 1200 하나 = 4자
    day = day_of(c, "김일")
    assert day.fill == 10_000 and day.units_floor == Fraction(5)   # (5 - 4) × 지어낸 단가 10,000


def test_two_items_in_one_house_over_five_units_are_not_filled():
    c = calc([od(1, it("a", 4), it("b", 2))])                   # 1200 + 600 = 6자
    assert day_of(c, "김일").fill is None


def test_each_house_is_filled_on_its_own_even_when_the_day_is_over_five():
    # 옛 규칙이면 하루 합 6자라 채움이 없었다 — 이제는 집마다 3자 · 3자라 둘 다 5자로 채운다.
    c = calc([od(1, it("a", 3)), od(2, it("b", 3))])
    day = day_of(c, "김일")
    assert day.fill == 40_000                                   # (5 - 3) × 10,000 × 두 집
    assert day.units_floor == Fraction(10)


def test_only_the_short_house_is_filled():
    c = calc([od(1, it("a", 6)), od(2, it("b", 2))])
    day = day_of(c, "김일")
    assert day.fill == 30_000 and day.units_floor == Fraction(11)   # 6 + 5


def test_unknown_amount_in_another_house_does_not_hold_the_fill():
    c = calc([od(1, it("a", 2)), od(2, it("b", 6, name="이름모를품목"))])
    day = day_of(c, "김일")
    assert day.fill == 30_000 and day.fill_held is None


def test_unknown_amount_in_the_short_house_holds_the_fill():
    c = calc([od(1, it("a", 2), it("b", 1, name="이름모를품목"))])
    day = day_of(c, "김일")
    assert day.fill is None and day.fill_held


def test_sized_item_alone_is_not_filled_its_base_price_is_the_minimum():
    c = calc([od(1, it("a", 4, name="공틀도어", width_mm=1200))], config=SIZED_CONFIG)
    assert day_of(c, "김일").fill is None


def test_sized_item_units_count_toward_the_house_but_only_plain_lines_pay_the_fill():
    # 공틀 2자 + 붙박이장 2자 = 4자 → 1자 모자람. 채움 바탕은 붙박이장 줄만(2자 · 20,000원) → 1자 10,000원.
    c = calc([od(1, it("a", 2, name="공틀도어", width_mm=600), it("b", 2))], config=SIZED_CONFIG)
    assert day_of(c, "김일").fill == 10_000


def test_filled_units_use_the_house_floor_and_old_snapshots_keep_the_day_rule():
    person = {"days": [{"units": 6, "fill": 1, "units_floor": 10, "min_units": 5}, {"units": 2, "fill": 1, "min_units": 5}]}
    add_filled_units(person)
    assert [d["units_filled"] for d in person["days"]] == [10.0, 5.0]
