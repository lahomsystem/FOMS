"""견적 계산 결과가 옛것과 새것에서 원 단위까지 같은지 견준다."""

from __future__ import annotations

import datetime
import itertools

import pytest

from foms.services.wdcalculator import pricing
from tests.areas.assistant.old_and_new import NEW, OLD, outcome, plain
from tests.support.cs_quote_support import CATEGORIES, HAUD, LAHOM, NOW, OPTION, PRODUCTS, catalog

DOORS = ("unknown", "hinged", "sliding")
ZERO = dict(LAHOM[0], id=990001, price_30cm=0, price_1cm=0, price_1m=0)
ODD = dict(LAHOM[0], id=990002, pricing_type="모르는 방식")
NAMELESS, NUMBERED = dict(LAHOM[0], id=990003, name=None), dict(LAHOM[0], id=990004, name=1000)
FREE = {"id": 990, "name": "합성 묶음", "options": [{"id": 1, "name": "값 없는 옵션", "price": 0}]}
BIG = catalog(extra=[ZERO, ODD, NAMELESS, NUMBERED], categories=[FREE])
#: 회사 브랜드 제품이 하나도 없는 계산기와, 기본 제품이 없는 계산기
OTHERS_ONLY = catalog(products=[p for p in PRODUCTS if pricing.product_brand(p) == pricing.BRAND_HAUD])
NO_DEFAULTS = catalog(products=[p for p in LAHOM if p["id"] not in {2, 5, 7}])


def _space(side, **fields):
    empty = dict(space="안방", product_ids=(), width_mm=2400, width_max_mm=0, height_mm=0, door="unknown",
                 handle="unknown", options=())
    return side.ask.QuoteSpace(**{**empty, **fields})


def _ask(side, *spaces, **fields):
    return side.ask.QuoteAsk(quote_request=True, brand=fields.pop("brand", "LAHOM"),
                             spaces=tuple(_space(side, **space) for space in spaces), **fields)


def _evaluated(side, spaces, *, book=BIG, rules=(), days=1.0, limits=None, **fields):
    check = side.check.PriceCheck(checked_at=NOW - datetime.timedelta(days=days))
    return side.calc.evaluate(_ask(side, *spaces, **fields), book, [side.calc.BuildRule(**rule) for rule in rules],
                              check=check, now=NOW, limits=side.limits.QuoteLimits(**(limits or {})))


def _same(spaces, **fields):
    old, new = (outcome(_evaluated, side, spaces, **fields) for side in (OLD, NEW))
    assert old == new, (spaces, fields)
    return new


@pytest.mark.parametrize("product", LAHOM, ids=lambda product: str(product["id"]))
def test_every_product_at_many_widths(product):
    for width, wide in itertools.product((1, 899, 1200, 1801, 2399, 2400, 3010, 12000), (0, 3600)):
        for door in DOORS:
            _same([{"product_ids": (product["id"],), "width_mm": width, "width_max_mm": wide, "door": door}])


@pytest.mark.parametrize("door", DOORS)
@pytest.mark.parametrize("book", [BIG, OTHERS_ONLY, NO_DEFAULTS], ids=["모두", "다른 브랜드만", "기본 제품 없음"])
def test_empty_product_is_filled_with_the_defaults(door, book):
    cases = [[{"door": door}], [{"door": door}, {"product_ids": (LAHOM[0]["id"],)}],
             [{"door": door, "furniture": "other"}], []]
    for spaces in cases:
        old, new = (side.calc._with_default_products(_ask(side, *spaces), book) for side in (OLD, NEW))
        assert plain(old) == plain(new)
        _same(spaces, book=book)
    if book is BIG:
        filled, was_filled = NEW.calc._with_default_products(_ask(NEW, {"door": door}), book)
        assert was_filled and filled.spaces[0].product_ids


def test_one_filled_space_counts_even_when_a_later_one_has_no_default():
    book = catalog(products=[p for p in LAHOM if p["id"] != 7])
    spaces = [{"door": "hinged"}, {"door": "sliding"}]
    old, new = (side.calc._with_default_products(_ask(side, *spaces), book) for side in (OLD, NEW))
    assert plain(old) == plain(new)
    assert new[1] and not new[0].spaces[1].product_ids


def _space_lines(side, space, **limits):
    return side.calc._space_lines(3, _space(side, **space), BIG, side.limits.QuoteLimits(**limits))


@pytest.mark.parametrize("space", [
    {"product_ids": (2,)}, {"product_ids": (2, 5, 7), "width_max_mm": 3000}, {"product_ids": ()},
    {"product_ids": (2,), "space": "기타", "height_mm": 2350, "handle": "push", "door": "hinged"},
    {"product_ids": (2,), "handle": "other"},
    {"product_ids": (2,), "options": ((OPTION, 2),)}, {"product_ids": (2,), "options": (("990:1", 1),)},
    {"product_ids": (2,), "options": (("없는:옵션", 1),)}, {"product_ids": (HAUD["id"],)},
    {"product_ids": (404404,)}, {"product_ids": (ZERO["id"],)}, {"product_ids": (ODD["id"],)},
    {"product_ids": (NAMELESS["id"], NUMBERED["id"])}, {"product_ids": (2,), "width_mm": 0},
], ids=str)
def test_lines_of_one_space(space):
    for limits in ({}, {"hinge_min_mm": 3300, "slide_min_mm": 3300, "hinge_half_mm": 100}):
        assert outcome(_space_lines, OLD, space, **limits) == outcome(_space_lines, NEW, space, **limits)
    _same([space])


def test_the_price_rule_is_handed_the_same_things(monkeypatch):
    """값을 셈하는 함수에 넘기는 제품 · 가로 · 옵션 · 기준이 같은지 본다."""
    handed = {}
    for side in (OLD, NEW):
        calls = handed.setdefault(side.name, [])
        real = side.calc.rule_price
        monkeypatch.setattr(side.calc, "rule_price", lambda *args, _real=real, _calls=calls, **named: (
            _calls.append((plain(args), plain(named))), _real(*args, **named))[1])
        _space_lines(side, {"product_ids": (2, 7), "width_max_mm": 3000, "options": ((OPTION, 2),)})
    assert handed["옛것"] == handed["새것"] and len(handed["새것"]) == 4
    assert all(named["categories"] == plain(BIG.option_categories) for _, named in handed["새것"])


@pytest.mark.parametrize("fields", [
    {}, {"days": 14.0}, {"days": 15.0}, {"brand": "HAUD"}, {"unknown": ("width",)}, {"size_in_attachment": True},
    {"rules": [{"item_id": "r", "max_height": 2300}]}, {"rules": [{"item_id": "r", "min_width": 2500}]},
    {"rules": [{"item_id": "r", "doors": frozenset({"sliding"})}]},
], ids=str)
def test_whole_quote_paths(fields):
    rooms = [[{"product_ids": (2,)}, {"product_ids": (5,), "space": "기타"}], [{"door": "hinged", "height_mm": 2400}],
             [{"width_mm": 0}], [{"product_ids": (2, 5)}, {"product_ids": (7,)}]]
    for spaces in rooms:
        _same(spaces, **fields)


def test_the_cases_really_reach_every_result():
    """견준 자료가 한쪽 길로만 몰리지 않았는지 본다."""
    results = [_same([{"product_ids": (2,)}, {"product_ids": (5,)}]), _same([{}], days=30.0), _same([{"width_mm": 0}]),
               _same([{"width_mm": 0}], size_in_attachment=True), _same([{"product_ids": (ZERO["id"],)}]),
               _same([{"product_ids": (ODD["id"],)}])]
    assert [found[1][1]["status"] for found in results] == ["ok", "needs_check", "ask", "size_in_drawing", "human", "human"]
    assert any("합계" in line for line in results[0][1][1]["lines"][1])
    assert len({found[1][1]["code"] for found in results[-2:]}) == 2 and CATEGORIES
