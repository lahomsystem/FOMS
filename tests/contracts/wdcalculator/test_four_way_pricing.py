"""서버의 견적 셈을 옛것과 새것에 똑같이 시켜 글자까지 견준다.

화면 셈과 서버 셈이 같은지는 ``test_server_pricing_contract.py`` 가 보고, 화면의 옛 셈과 새 셈은
``tests/frontend/estimate/twin/money.test.ts`` 가 본다. 여기까지 셋을 이으면 네 셈이 모두 같다.
"""

from __future__ import annotations

import random
from typing import Any, Callable

import pytest

from foms.areas.estimate.service import pricing as new
from foms.services.wdcalculator import pricing as old
from tests.contracts.wdcalculator import test_server_pricing_contract as screen

LEAST = 3000
MADE = [
    {"id": 9001, "name": "시험 슬라이딩", "category": "슬라이딩", "pricing_type": "30cm", "price_30cm": 102000, "price_1cm": 3400},
    {"id": 9002, "name": "시험 붙박이장", "category": "붙박이장", "pricing_type": "30cm", "price_30cm": 84400, "price_1cm": 2820},
    {"id": 9003, "name": "시험 둘 다", "category": "붙박이 슬라이딩", "pricing_type": "1m", "price_1m": 333333},
    {"id": "9004", "name": "하우드 글 번호", "pricing_type": "1m", "price_1m": "123456.7"},
    {"id": "made-5", "name": "글자 단가", "pricing_type": "1m", "price_1m": "미정"},
    {"id": 9006, "name": "모르는 방식", "pricing_type": "2m", "price_1m": 500000},
    {"id": 9007, "name": " 하우드 빈 단가", "pricing_type": "30cm", "brand": "LAHOM"},
    {"id": 9008, "name": None, "category": ["붙박이"], "pricing_type": "30cm", "price_30cm": -30000, "price_1cm": True, "brand": "HAUD"},
]
PRODUCTS = [None, "깨진 칸", *screen.PRODUCTS, *MADE]
WIDTHS = [0, -900, None, "", "0", "글", 1, 9, 10, 11, 299, 300, 301, 310, 311, 599, 600, 601, 1499, 1500, 1501, 2399, 2400, 2401,
          2840, 2841, 2849, 2850, 2851, 1800.5, "2400", " 900 ", "2,400", 987654321, float("inf"), float("nan"), [2400], True]
WIDTH_TEXTS = ["", None, "0", "00.0", "0 0", "abc", "2400", "1200+800", "(2400)"]
AMOUNTS = [0, 1, 5000, 30000.5, -20000, 0.1, "7000", "7,000", "", None, float("inf"), [45000], {}]
FEES = [None, [], "글", {}, [5], [None], ["깨진 값", {"name": "이름만"}]]
NAMES = ["서랍장", "조명", "", None, 0, ["이름"]]
QUANTITIES = [0, 1, 2, 3, 10, 0.5, 1.3, -1, 100000, "2", "두 개", "", None]
COUPONS = [11000, 0, 1e12, "11000", "만원", -5000, None, 10999.5]


def answer(work: Callable[[], Any]) -> str:
    """돌려준 값을 글로 적는다. 멈추면 무슨 오류로 멈췄는지 적는다."""
    try:
        return repr(work())
    except Exception as error:  # noqa: BLE001 — 어떤 오류로 멈추는지까지 견준다
        return f"멈춤 {type(error).__name__}: {error}"


def assert_same(cases: list[tuple], work: Callable[..., Any], least: int) -> list[str]:
    """두 셈에 같은 값을 넣어 견주고, 옛 답을 돌려준다."""
    was = [answer(lambda: work(old, *case)) for case in cases]
    now = [answer(lambda: work(new, *case)) for case in cases]
    different = [(case, one, other) for case, one, other in zip(cases, was, now) if one != other]
    assert not different, f"{len(different)}건이 다르다. 첫 자리: {different[0]}"
    assert len(cases) >= least
    return was


def _fees(pick: random.Random) -> Any:
    if pick.random() < 0.15:
        return pick.choice(FEES)
    return [{"name": "추가", "amount": pick.choice(AMOUNTS)} for _ in range(pick.randrange(4))]


def _component(pick: random.Random) -> Any:
    if pick.random() < 0.02:
        return pick.choice([None, 5, "글"])
    part = {"widthMm": pick.choice(WIDTHS), "additionalFees": _fees(pick)}
    if pick.random() < 0.15:
        part["widthInput"] = pick.choice(WIDTH_TEXTS)
    if pick.random() < 0.3:
        prices = {"price_1m": pick.choice(AMOUNTS), "price_30cm": pick.choice(AMOUNTS), "price_1cm": pick.choice([1, 2820, "3000", 0])}
        return {**part, "mode": "manual", "manualPricing": pick.choice([None, "글", *[{"pricing_type": t, **prices} for t in ("1m", "30cm", "", "x")]])}
    ids = [*(p["id"] for p in PRODUCTS if isinstance(p, dict)), "2", "", None, 777777]
    return {**part, "mode": pick.choice(["select", "select", "direct", None]), "productId": pick.choice(ids)}


def _option(pick: random.Random) -> Any:
    if pick.random() < 0.05:
        return pick.choice([None, "깨진 줄"])
    return {"name": pick.choice(NAMES), "price": pick.choice(AMOUNTS), "quantity": pick.choice(QUANTITIES)}


def _estimates() -> list[tuple]:
    pick = random.Random(20260301)
    every_width = [([{"mode": "select", "productId": p["id"], "widthMm": width}], PRODUCTS, [])
                   for p in PRODUCTS if isinstance(p, dict) for width in WIDTHS]
    mixed = [([_component(pick) for _ in range(pick.choice([1, 1, 2, 3, 4]))], PRODUCTS, [_option(pick) for _ in range(pick.randrange(6))])
             for _ in range(LEAST)]
    known = [(case["components"], case["products"], case["options"]) for case in screen._cases()]
    return [*every_width, *mixed, *known, ([], PRODUCTS, []), (None, None, None)]


def test_one_estimate_costs_the_same():
    was = assert_same(_estimates(), lambda side, *case: side.compute_estimate(*case), LEAST)
    assert sum(one.startswith("EstimateMath") for one in was) > LEAST / 2  # 멈춘 답만 견주면 아무것도 확인하지 못한다
    assert {"WidthInputError", "EstimateInputError"} <= {one.split()[1].rstrip(":") for one in was if one.startswith("멈춤")}


def test_several_estimates_add_up_the_same():
    pick = random.Random(777)
    cases = []
    for _ in range(LEAST):
        rows = [pick.choice([None, 5, *[{"basePrice": pick.choice(AMOUNTS), "additionalPrice": pick.choice(AMOUNTS)}] * 8])
                for _ in range(pick.randrange(7))]
        cases.append((rows, pick.choice(COUPONS), pick.choice(AMOUNTS), pick.choice([True, False, None, 0])))
    known = screen._aggregate_cases([screen._server(case) for case in screen._cases()])
    cases += [(case["estimates"], case["coupon"], case["shipping"], case["included"]) for case in known]
    assert_same([*cases, (None,), ([],)], lambda side, *case: side.aggregate_totals(*case), LEAST)


def test_numbers_products_and_options_read_the_same():
    texts = [*WIDTHS, *WIDTH_TEXTS, *AMOUNTS, *QUANTITIES, "0x1F", "0b101", "0o17", "0xZ", "-0x10", "1e3", ".5", "+Infinity", "-Infinity",
             "\ufeff7", "２４００", [1, 2], [[3]], 0.5, 1.5, -0.5, -1.5, 2.4999, -0.0]
    assert_same([(text,) for text in texts], lambda side, value: (side.js_number(value), side.find_product(PRODUCTS, value)), 60)
    assert_same([(text,) for text in texts], lambda side, value: side.won(value), 60)
    assert_same([(p,) for p in PRODUCTS[2:]], lambda side, product: (side.product_brand(product), side.min_price_width_mm(product)), 30)
    refs = [*screen.OPTION_REFS, "0:0", "1:2:3"]
    categories = [None, {"id": 1}, {"id": 0, "name": "깨짐", "options": [None]}, *screen.CATEGORIES]
    assert_same([([(ref, quantity)], categories) for ref in refs for quantity in QUANTITIES], lambda side, *case: side.option_rows(*case), 100)
    assert_same([([], None), ([("0:0", 1)], None)], lambda side, *case: side.option_rows(*case), 2)


@pytest.mark.parametrize("name", ["PRICING_TYPES", "BRAND_LAHOM", "BRAND_HAUD", "__all__"])
def test_names_other_code_reads_are_the_same(name):
    assert getattr(new, name) == getattr(old, name)
