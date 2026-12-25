"""실측 현황의 셈하는 함수들이 옛 함수와 같은 답을 내는지 본다. DB 를 읽지 않는 것만 모았다."""
from __future__ import annotations

import copy
import itertools
from dataclasses import asdict
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
from flask import request

from foms.api.measurement import routes as old_api
from foms.areas.measure.schemas import dates as new_dates
from foms.areas.measure.schemas import filters as new_filters
from foms.areas.measure.schemas import region as new_region
from foms.areas.measure.schemas import visit_time as new_time
from foms.areas.measure.service import glance as new_glance
from foms.areas.measure.service import tablet_cards as new_cards
from foms.services import measurement_dashboard_filters as old_filters
from foms.services import measurement_dates as old_dates
from foms.services import measurement_time as old_time
from foms.services.measurement import site_memo as old_memo
from foms.services.measurement import visit_check as old_glance
from foms.web.measurement import dashboard as old_web

TODAY = date(2026, 12, 16)


def answer(function, *args, **kwargs):
    """돌려준 값. 오류가 나면 오류의 종류와 글을 준다."""
    try:
        return "값", function(*args, **kwargs)
    except Exception as error:  # 어떤 오류든 옛것과 새것이 같은지 견준다.
        return type(error).__name__, str(error)


def same(old, new, *args, **kwargs):
    """옛것과 새것에 같은 자료를 따로 베껴 넣고 견준다. 옛 답을 준다."""
    was = answer(old, *copy.deepcopy(args), **copy.deepcopy(kwargs))
    now = answer(new, *copy.deepcopy(args), **copy.deepcopy(kwargs))
    assert now == was, (args, kwargs)
    return was


# ---------------------------------------------------------------- 주소에 붙은 거르는 값

DAY_WORDS = (None, "", "  ", " 2026-12-16 ", "2026-12-01", "2026-13-40", "spam", "2026-1-2", "9999-12-31")
#: 석 달(92일)의 바로 앞 · 꼭 맞는 날 · 바로 뒤.
RANGE_ENDS = ("2027-03-02", "2027-03-03", "2027-03-04", "2028-01-01", "2026-11-01")


def _same_filters(app, query: dict):
    with app.test_request_context("/erp/measurement?" + urlencode({k: v for k, v in query.items() if v is not None})):
        was = answer(old_filters.parse_measurement_dashboard_filters, request, TODAY)
        now = answer(new_filters.parse_measurement_dashboard_filters, request, TODAY)
    if was[0] == "값":
        was, now = ("값", asdict(was[1])), ("값", asdict(now[1]))
    assert now == was, query
    return was


def test_filters_read_days_the_same(app):
    seen = [
        _same_filters(app, {"date_from": first, "date_to": last, "date": day})
        for first, last, day in itertools.product(DAY_WORDS, DAY_WORDS + RANGE_ENDS, DAY_WORDS)
    ]
    kinds = {(kind, value["use_range"], value["use_single_day"]) for kind, value in seen if kind == "값"}
    assert kinds == {("값", True, False), ("값", False, True)}
    assert "OverflowError" in {kind for kind, _value in seen}


def test_filters_read_words_the_same(app):
    words = (None, "", " 시험 ", "없음")
    for q, search, manager, picked, open_map in itertools.product(words, words, words, words, (None, "1", "0", " 1")):
        _same_filters(app, {"q": q, "search": search, "manager": manager, "manager_filter": picked, "open_map": open_map})


# ---------------------------------------------------------------- 방문 시간 글

ODD_TIMES = (
    None, "", "  ", "-", "--", " - ", "미정", "없음", "조율", "spam", "SPAM 3시", "am", "PM", "All Day", "all day 3시", "종일", "오전 종일",
    "오전: 11~/오후 2시반~", "오전: 11~ 12시반/오후 2시반~", "오후 5시-5시30분", "저녁/오전", "낮밤", "밤 12시", "２시", "9", "11tl", 9, 13.5, 0,
    [], {}, "9시 60분", "9시 59분", "9:", "123시", "2026-12-16 10:30", "오후2시, 오전 9시", "3시 오전", "오전 3시 오후", "10시30", "7 : 05",
    "0:30", "새벽 5시반", "아침", "저녁", "오후\n4시",
)


def test_visit_times_read_the_same():
    marks = ("", "오전 ", "오후 ", "오전/오후 ", "오후/오전 ", "저녁", "밤 ", "낮", "새벽", "아침 ", "am ", "PM", "종일 ")
    clocks = tuple(f"{hour}{tail}" for hour, tail in itertools.product(range(26), ("시", ":00", "시 30분", ":60", "~11시")))
    texts = [mark + clock + after for mark, clock, after in itertools.product(marks, clocks, ("", " 오후"))]
    minutes = {
        same(old_time.parse_measurement_time_minutes, new_time.parse_measurement_time_minutes, text)
        for text in (*ODD_TIMES, *marks, *texts)
    }
    assert ("값", None) in minutes and len(minutes) > 40
    for text in (*ODD_TIMES, *marks, *texts):
        same(old_time.measurement_glance_time_key, new_time.measurement_glance_time_key, text)


# ---------------------------------------------------------------- 주문에 적힌 실측 날짜

DATE_WORDS = (
    None, "", "  ", "2026-12-16", " 2026-12-17 ", "2026-12-17,2026-12-16", "2026-12-16, 2026-12-16,", "추후통보", "추후통보,2026-12-18",
    "2026-12-16T10:00:00", "2026.12.16", "2026-02-30", ",,", 20261216, date(2026, 12, 20), datetime(2026, 12, 21, 9),
)


def _row(kind="measurement", day="2026-12-16", source="beta_schedule") -> SimpleNamespace:
    return SimpleNamespace(kind=kind, date=day, source=source)


SCHEDULES = (
    None, [], [_row()], [_row(source="legacy_column", day="2026-12-19"), _row(day="2026-12-22")],
    [_row(kind="construction", day="2026-12-23"), _row(day=None), _row(day="못 읽는 글"), SimpleNamespace(kind="measurement", date="2026-12-24")],
)
ITEMS = (
    None, [{"measurement_date": "2026-12-25"}, "품목 아님", {"measurement_date": None}, {}],
    [{"measurement_date": "2026-12-26", "cancelled": True}, {"measurement_date": "2026-12-16,2026-12-27"}],
)


def _same_dates(order) -> tuple:
    return same(old_dates.extract_all_measurement_dates, new_dates.extract_all_measurement_dates, order)


def test_order_dates_are_gathered_the_same():
    found = set()
    for is_erp, column, erp_day, schedule, items in itertools.product((True, False), DATE_WORDS, DATE_WORDS, SCHEDULES, ITEMS):
        document = {"schedule": {"measurement": {"date": erp_day}}, "items": items}
        order = SimpleNamespace(is_erp_order=is_erp, structured_data=document, measurement_date=column, schedule_dates=schedule)
        found.add(tuple(_same_dates(order)[1]))
    assert () in found and max(map(len, found)) >= 5


@pytest.mark.parametrize("document", [
    None, "글", [], {}, {"schedule": None}, {"schedule": {}}, {"schedule": "글"}, {"schedule": {"measurement": "2026-12-16"}},
    {"schedule": {"measurement": []}}, {"schedule": {"measurement": {}}}, {"schedule": {"measurement": {"time": "오전"}}},
    {"products": [{"measurement_date": "2026-12-28"}]},
])
def test_broken_documents_are_read_the_same(document):
    for is_erp, schedule in itertools.product((True, False, None), SCHEDULES):
        _same_dates(SimpleNamespace(
            is_erp_order=is_erp, structured_data=document, measurement_date="2026-12-15", schedule_dates=schedule))
    _same_dates(SimpleNamespace(structured_data=document))
    _same_dates(SimpleNamespace())


# ---------------------------------------------------------------- 시 · 군 · 구 표

@pytest.mark.parametrize("name", ["MEASUREMENT_SIGUNGU_TO_SIDO", "MEASUREMENT_SIGUNGU_ALIASES"])
def test_region_tables_are_the_same(name):
    was, now = getattr(old_api, name), getattr(new_region, name)
    assert was and list(now.items()) == list(was.items())


# ---------------------------------------------------------------- 휴대폰 한눈 목록의 담당 묶음

NAMES = ("시험가", " 시험가 ", "시험나", "-", "", None, "Test", "test", 7)
PHONES = (None, "", "-", " 010-0000-0001 ", "010-0000-0002", 5)
VISIT_TIMES = ("오후", "9시", "오전", "2시", "종일", None, "9시")


def _glance_rows(names) -> list[dict]:
    """이름 차례대로 줄을 만들고 전화 · 다녀옴 · 방문 시간을 돌려 가며 붙인다."""
    documents = (None, {}, {"schedule": None}, {"schedule": {"measurement": "글"}})
    rows = []
    for number, name in enumerate(names):
        timed = {"schedule": {"measurement": {"time": VISIT_TIMES[number % len(VISIT_TIMES)]}}}
        rows.append({
            "id": number, "manager_name": name, "manager_phone": PHONES[number % len(PHONES)],
            "measurement_visit_done": number % 3 == 0,
            "structured_data": documents[number // 5 % 4] if number % 5 == 4 else timed,
        })
    return rows


@pytest.mark.parametrize("slots", [None, {}, {"시험나": 1}, {"시험가": 3, "test": 3}, {"시험가": 0}, {f"사람{n}": n + 1 for n in range(8)}])
def test_glance_groups_are_the_same(slots):
    crowd = [f"사람{number}" for number in range(12)]
    lists = [
        None, [], _glance_rows(NAMES), _glance_rows([name for name in NAMES for _ in range(4)]),
        _glance_rows(crowd + crowd[::-1]), _glance_rows(["시험가"] * 15), _glance_rows(["밖"] + crowd), [{}, {"manager_name": "시험가"}],
        *(_glance_rows(names) for names in itertools.product(("시험가", "시험나", "-", "test"), repeat=4)),
    ]
    for rows in lists:
        kind, groups = same(old_glance.build_measurement_glance_groups, new_glance.build_measurement_glance_groups, rows, slots)
        assert kind == "값" and bool(groups) == bool(rows)


# ---------------------------------------------------------------- 태블릿 카드

def test_tablet_cards_are_the_same():
    days = [(TODAY + timedelta(days=number)).isoformat() for number in (-400, -1, 0, 1, 5, 6, 7, 30)]
    words = (*days, None, "", "추후통보", " 2026-12-17 , 2026-12-16", ",2026-12-16", "2026-02-30", date(2026, 12, 18), datetime(2026, 12, 18))
    stages = (None, {}, {"workflow": {"stage": "MEASURE"}}, {"workflow": {"stage": "DRAWING"}}, {"workflow": {"stage": "모르는 단계"}})
    statuses = ("RECEIVED", "COMPLETED", "AS_COMPLETED", None)
    orders = [
        SimpleNamespace(id=number, measurement_date=day, structured_data=document, status=status, measurement_completed=done,
                        is_erp_order=bool(number % 2), erp_stage_code=None)
        for number, (day, document, status, done) in enumerate(itertools.product(words, stages, statuses, (True, False, None)))
    ]
    kind, (cards, buckets) = same(old_web._build_tablet_card_view, new_cards._build_tablet_card_view, orders, TODAY)
    assert kind == "값" and len(cards) == len(orders) and all(buckets.values())
    bare = [SimpleNamespace(id=1, structured_data={}, status="RECEIVED"), SimpleNamespace(id=2, structured_data=None, is_erp_order=False)]
    same(old_web._build_tablet_card_view, new_cards._build_tablet_card_view, bare, TODAY)
    same(old_web._build_tablet_card_view, new_cards._build_tablet_card_view, [], TODAY)
    # 오늘에 시각까지 붙어 오면 옛것은 남은 날을 비운다.
    same(old_web._build_tablet_card_view, new_cards._build_tablet_card_view, orders[:9], datetime(2026, 12, 16, 9))


# ---------------------------------------------------------------- 카드에 적는 현장 메모

def test_site_memos_are_the_same():
    words = (None, "", "  ", " 시험 메모 ", 7)
    notes = (None, "글", {}, *({"address_note": one, "phone_note": two, "measurement_note": one} for one in words for two in words))
    navers = (None, "글", {}, {"shipping_memo": " 문 앞 "}, {"shipping_memo": 3})
    documents = (None, "글", [1], *({"notes": note, "naver": naver} for note in notes for naver in navers))
    counts = {
        same(old_memo.build_site_memo, new_glance.build_site_memo, SimpleNamespace(structured_data=document, notes=note))[1]["site_memo_count"]
        for document, note in itertools.product(documents, words)
    }
    assert counts == {0, 1, 2, 3, 4, 5}
    same(old_memo.build_site_memo, new_glance.build_site_memo, SimpleNamespace())
