"""설치 시공비 — 크기별 값(공틀도어 · 냉장고장 리폼 · 이전 시공 · 홈바장 5자 미만, 설계서 §5.1.3-1, 12-14).

단가 숫자는 꾸민 값이다(저장소 공개 — 실제 단가는 운영 설정에만 있다).
"""
from __future__ import annotations

import copy
from fractions import Fraction

import pytest

from foms.services.installer_pay.classify import find_category, match_key
from foms.services.installer_pay.lines import LineOverride
from foms.services.installer_pay.order_input import item_width_mm
from foms.services.installer_pay.sized import REASON_SIZE_CHECK, sized_price
from tests.domains._installer_pay_support import CONFIG, D, calc, it, lines_of, od

BASE, STEP = 1_000, 100
EXTRAS = [
    {"key": "gongtle_1500", "label": "공틀도어 기본", "unit_price": BASE},
    {"key": "gongtle_extra", "label": "공틀도어 1자 추가", "unit_price": STEP},
    {"key": "fridge_reform_2300", "label": "리폼 2300", "unit_price": 2_300},
    {"key": "fridge_reform_2600", "label": "리폼 2600", "unit_price": 2_600},
    {"key": "fridge_reform_3000", "label": "리폼 3000", "unit_price": 3_000},
    {"key": "move_8", "label": "이전 8자", "unit_price": 800},
    {"key": "move_13", "label": "이전 13자", "unit_price": 1_300},
    {"key": "homebar_small", "label": "홈바장 5자 미만", "unit_price": 500},
]
SIZED_CONFIG = copy.deepcopy(CONFIG)
SIZED_CONFIG["category_rules"] = [
    {"contains": "냉장고장리폼", "category": "냉장고장 리폼"},
    {"contains": "공틀", "category": "공틀도어"},
    {"contains": "이전", "category": "이전 시공"},
    {"contains": "냉장고", "category": "냉장고장"},
    {"contains": "홈바", "category": "주문가구"},
] + CONFIG["category_rules"]
SIZED_CONFIG["price_versions"][0]["rates"].update({"주문가구": 200, "냉장고장": 300})
SIZED_CONFIG["price_versions"][0]["extras"] += EXTRAS
VERSION = SIZED_CONFIG["price_versions"][0]


def _line(name, units=Fraction(3), width=None, workers=("김일",), config=SIZED_CONFIG, overrides=()):
    c = calc([od(1, it("1", units, workers, name=name, width_mm=width))], config=config, overrides=overrides)
    return lines_of(c)


# --------------------------------------------------------------------------- #
# 공틀도어 — 1500 까지 기본, 넘는 몫은 1자(300)마다 더하고 1자가 안 되면 버린다
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("width, steps", [(1200, 0), (1500, 0), (1700, 0), (1799, 0), (1800, 1), (2100, 2)])
def test_gongtle_base_plus_full_steps_only(width, steps):
    (line,) = _line("공틀도어", width=width)
    assert line.category == "공틀도어"
    assert line.amount == BASE + steps * STEP and not line.checks
    assert line.price_label.startswith(f"가로 {width} · 기본")


def test_gongtle_split_between_two_workers():
    lines = _line("공틀도어", width=1800, workers=("김일", "이이"))
    assert sorted(ln.amount for ln in lines) == [(BASE + STEP) // 2] * 2


@pytest.mark.parametrize("name, width", [("수납 + 공틀도어", 1500), ("공틀도어", None)])
def test_gongtle_two_products_or_unreadable_width_needs_check(name, width):
    (line,) = _line(name, width=width)
    assert line.amount is None and REASON_SIZE_CHECK in line.checks and line.price_label is None


def test_line_amount_override_clears_size_check():
    ov = LineOverride(D, "김일", 1, "1", amount=9_999)
    (line,) = _line("공틀도어", width=None, overrides=[ov])
    assert line.amount == 9_999 and not line.checks and line.price_label is None


def test_missing_extras_key_is_no_rate():
    cfg = copy.deepcopy(SIZED_CONFIG)
    cfg["price_versions"][0]["extras"] = [e for e in cfg["price_versions"][0]["extras"]
                                          if e["key"] != "gongtle_extra"]
    (line,) = _line("공틀도어", width=1800, config=cfg)
    assert line.amount is None and line.checks and REASON_SIZE_CHECK not in line.checks


# --------------------------------------------------------------------------- #
# 냉장고장 리폼 · 이전 시공 · 홈바장
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("width, amount", [(2000, 2_300), (2300, 2_300), (2301, 2_600), (3000, 3_000)])
def test_fridge_reform_tiers(width, amount):
    (line,) = _line("냉장고장 (리폼)", width=width)
    assert line.category == "냉장고장 리폼" and line.amount == amount


def test_fridge_reform_over_table_needs_check():
    (line,) = _line("냉장고장리폼", width=3100)
    assert line.amount is None and REASON_SIZE_CHECK in line.checks


@pytest.mark.parametrize("units, amount", [(Fraction(8), 800), (Fraction(12), 1_300), (Fraction(13), 1_300)])
def test_move_tiers(units, amount):
    (line,) = _line("이전시공", units=units)
    assert line.category == "이전 시공" and line.amount == amount


def test_move_out_of_table_needs_check():
    (line,) = _line("이전시공", units=Fraction(14))
    assert line.amount is None and REASON_SIZE_CHECK in line.checks
    assert sized_price("이전 시공", "이전시공", None, Fraction(0), VERSION, "단가 없음").reason == REASON_SIZE_CHECK


def test_homebar_under_five_units_is_one_piece_price():
    (line,) = _line("홈바장", units=Fraction(4))
    assert line.amount == 500 and line.price_label == "홈바장 5자 미만"


def test_homebar_five_units_or_more_uses_unit_rate():
    (line,) = _line("홈바장", units=Fraction(6))
    assert line.amount == 6 * 200 and line.price_label is None


def test_other_categories_are_untouched():
    assert sized_price("붙박이장", "붙박이장", 2000, Fraction(3), VERSION, "단가 없음") is None
    (line,) = _line("붙박이장", units=Fraction(3), width=2000)
    assert line.amount == 3 * 10_000 and line.price_label is None


# --------------------------------------------------------------------------- #
# 이름 열쇠 · 가로 읽기
# --------------------------------------------------------------------------- #
def test_match_key_drops_brackets():
    assert match_key("냉장고장 (리폼)") == match_key("키친핏 냉장고장 [리폼]")[3:] == "냉장고장리폼"
    assert find_category("키친핏 냉장고장 (리폼)", SIZED_CONFIG["category_rules"]) == "냉장고장 리폼"


@pytest.mark.parametrize("item, expected", [
    ({"spec_rows": [{"spec_width": "1100", "spec_height": "2170"}]}, 1100),
    ({"spec_rows": [{"spec_width": "1,800"}, {"spec_width": 1800}]}, 1800),
    ({"spec_rows": [{"w": "1700"}]}, 1700),
    ({"spec_rows": [{"spec_width": "1700"}, {"spec_width": "1500"}]}, None),   # 값이 둘
    ({"spec_rows": [{"spec_width": "사진참조"}]}, None),
    ({"spec_rows": [{"spec_width": "1710 + 4060"}]}, None),
    ({"spec_rows": [{"spec_width": ""}], "spec_width": "2300"}, 2300),         # 줄에 없으면 품목 칸
    ({}, None),
    ("문자열", None),
])
def test_item_width_mm(item, expected):
    assert item_width_mm(item) == expected


@pytest.mark.parametrize("name, expected", [("공틀 도어 교체", "도어 교체"), ("공틀도어만", "도어 교체"),
                                            ("공틀도어", "공틀도어"), ("수납 + 공틀도어", "공틀도어")])
def test_gongtle_door_replacement_is_door_replacement(name, expected):
    assert find_category(name) == expected
