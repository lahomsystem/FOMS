"""화면 필터: 같은 값을 넣으면 옛 함수와 새 함수가 같은 답을 내는가."""
from __future__ import annotations

from itertools import product
from typing import Any

import pytest

import foms.services.erp_template_filters as old
from foms.areas.frame import filters as new

TEXTS: list[Any] = [None, "", " ", "-", "상담", "0", "3600", "3600x600", "3600*600", "5700(2402+1864+1638)",
                    "2352+2100+2860", "5700,4512,2300", "1000(700,750)", "1,000", "12.5+3", "붙박이장 2400", "장 W2400",
                    "거실장(3600)", "붙박이장3600, 화장대 900", "가 , , 나 ", ",", " , ", "  가+ 나 / ", "제품명 120W", " 제품명 120W ",
                    "제품명120W , 화장대 90W", "120W", "120W, 90W", "가 120w", "몰딩여닫이 3600 3600", "3600 3600 3600",
                    "가 3600  3600 , 나 36 3600", "(3600)", "()", "1.2.3", "1.2.3+900", ".", "가+900", "600(2+3)+(1,2)300", " 0 ", 0, 3600, 12.5, -5, True, False, [], {}]
PHONES: list[Any] = [None, "", "-", "01000001234", "010-0000-1234", "0100000123", "0200000000", "020000000",
                     "02-000-0000", "03100000000", "0310000000", "1234", "010-0000-0001 /010-0000-0002",
                     "010-0000-0001, 0200000000", "01000000001;0310000000\n1588-0000", "010-0000-0001,", " , ", "/",
                     "01100001234", "0110001234", "021234567", "0212345678", "02123456", "02123456789", "82-10-0000-1234", 1000001234, "전화 없음"]
TIMES: list[Any] = [None, " ", " 10시 ", "종일 10시", "ALL DAY 3시", "오전 11:59", "12:00", "11:59", "am 12시", "아침 12시", "새벽 12:30", " 오전 12시", "오후 12시",
                    "", "-", "미정", "종일", "All Day", "10~2시", "오전 12시", "12시", "1시", "7시", "13:30", "09:00",
                    "오전", "아침", "새벽", "AM", "amx", "오후", "낮", "저녁", "밤", "PM", "오후 2시", "오전 10시", 9]
ORDERERS: list[Any] = [None, "", "라홈", " 라홈 ", "다른곳", 5]
AMOUNTS: list[Any] = [None, "", 1, 1.0, 0.4, 0.6, 50000, 100000, 200000, 400000, " 70,000 ", False, "0", "²", {}, {"amount": 300000},
                      {"amount": 0, "raw": "70,000"}, {"raw": 80000}, {"amount": {"raw": 5}}, [], (1,), 0, 300000, 500000, 123456, "300,000원", "500000", "-1", -7, 3.5, "abc", True]


@pytest.mark.parametrize("name", ["eval_spec_width_mm", "spec_w300_filter", "spec_w300_value", "strip_product_w_filter",
                                  "split_count_filter", "split_list_filter", "payment_confirmed_bool",
                                  "coerce_deposit_amount"])
def test_one_value(name: str) -> None:
    for value in [*TEXTS, *AMOUNTS, "true", " True ", "1", "yes", "on", "off", "false", 2, 0.0]:
        assert _answer(getattr(new, name), value) == _answer(getattr(old, name), value), (name, value)


def _answer(function: Any, *args: Any) -> Any:
    try:
        value = function(*args)
        return "값", type(value), value
    except Exception as err:  # noqa: BLE001 — 옛 함수가 내는 오류도 같아야 한다
        return "오류", type(err)


def test_splitting_with_another_mark() -> None:
    for value, sep in product(TEXTS, [",", "/", "+"]):
        for name in ("split_count_filter", "split_list_filter"):
            assert _answer(getattr(new, name), value, sep) == _answer(getattr(old, name), value, sep)


def test_phones() -> None:
    for value in PHONES:
        assert new.format_phone_filter(value) == old.format_phone_filter(value), value
        assert new.format_phone_no_prefix(value) == old.format_phone_no_prefix(value), value


def test_item_widths() -> None:
    rows: list[Any] = [None, [], [{"spec_width": "3600"}, {"w": "900"}, "깨짐", {}], [{"spec_width": "상담"}]]
    items: list[Any] = [None, "글", {}]
    rows += [[{"w": "900"}], [{"spec_width": "", "w": 600}, {"spec_width": "1000", "w": "5"}], ["글"], "글", ({"w": 1},)]
    for spec_rows, width in product(rows, TEXTS[:12]):
        items.append({"spec_rows": spec_rows, "spec": width, "spec_width": width})
        items.append({"spec_rows": spec_rows, "spec_w": width, "w": width})
    for width in ["3600", "90000", "상담", "2352+2100+2860", ""]:  # 폭이 커야 나누는 수가 하나 어긋난 것도 드러난다
        items += [{"spec_width": width}, {"spec": width}, {"spec_width": width, "spec": "777"}, {"spec_rows": [{"w": width}]}]
    for item in items:
        for name in ("item_spec_w300_display", "item_spec_w300_value"):
            assert _answer(getattr(new, name), item) == _answer(getattr(old, name), item), (name, item)


def test_schedule_words() -> None:
    for date, time in product([None, "", "-", "2030-01-02", "상담"], TIMES):
        assert _answer(new.schedule_datetime_display, date, time) == _answer(old.schedule_datetime_display, date, time)


def test_time_colors() -> None:
    for value in TIMES:
        assert new.meas_daypart(value) == old.meas_daypart(value), value


def test_coin_next_to_deposit() -> None:
    assert new.LAHOM_STANDARD_DEPOSIT_AMOUNTS == old.LAHOM_STANDARD_DEPOSIT_AMOUNTS
    for orderer, amount in product(ORDERERS, AMOUNTS):
        assert new.lahom_deposit_gold(orderer, amount) == old.lahom_deposit_gold(orderer, amount), (orderer, amount)
    assert new.lahom_deposit_gold("라홈") is old.lahom_deposit_gold("라홈") is False


def test_card_schedule() -> None:
    order = type("Order", (), {"stage": "실측", "stage_code": "MEASURE", "measurement_date": "2030-01-02",
                               "construction_date": None})()
    rows = [{}, {"stage": "실측", "stage_code": "MEASURE", "measurement_date": "2030-01-02", "construction_date": "2030-02-03"},
            {"stage": "시공", "stage_code": "CONSTRUCTION", "measurement_date": "2030-01-02", "construction_date": "2030-02-03"},
            {"stage": "실측", "measurement_date": "2030-01-02"}, {"stage": "시공", "construction_date": "2030-02-03"},
            {"stage_code": "CONSTRUCTION", "construction_date": "2030-02-03"}, {"stage_code": "MEASURE", "measurement_date": "2030-01-02"}]
    days = {"measurement_date": "2030-01-02", "construction_date": "2030-02-03"}
    rows += [{"stage": stage, **days} for stage in ("실측", "시공", "시공대기", "생산", "출고", "도면", "완료", "AS", "접수")]
    rows += [{"stage_code": code, **days} for code in ("RECEIVED", "MEASURE", "DRAWING", "PRODUCTION", "CONSTRUCTION", "COMPLETED", "AS")]
    for target in (order, None, object(), *rows, *(type("Order", (), row)() for row in rows)):
        assert _answer(new.queue_card_schedule_filter, target) == _answer(old.queue_card_schedule_filter, target)


class _Book:
    def __init__(self) -> None:
        self.kept: dict[tuple[str, str], Any] = {}

    def add_app_template_filter(self, function: Any, name: str | None = None) -> None:
        self.kept["filter", name or function.__name__] = function

    def add_app_template_global(self, function: Any, name: str | None = None) -> None:
        self.kept["global", name or function.__name__] = function


def test_registers_the_same_names() -> None:
    before, after = _Book(), _Book()
    old.register_erp_template_filters(before)
    new.register_erp_template_filters(after)
    assert set(after.kept) == set(before.kept)
    for key, function in before.kept.items():
        if function.__module__ != old.__name__:
            assert after.kept[key] is function, key
        else:
            assert after.kept[key].__name__ == function.__name__, key
    assert new.__all__ == old.__all__
