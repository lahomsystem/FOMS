"""쉬는 날 신청의 작은 규칙: 화면을 거치지 않고 옛 함수와 새 함수에 같은 것을 물어본다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from foms.areas.dayoff.service import requests as new_code
from foms.services import installer_dayoff as old_code

WORKERS = ["글자", {"name": ""}, {"name": "가짜기사"}, {"name": " 가짜 둘 "}, {}]


@pytest.mark.parametrize("day", [datetime.date(2026, 12, 16), datetime.date(2026, 12, 31), datetime.date(2024, 2, 25)])
def test_받은_날부터_이레_뒤가_첫날이다(day) -> None:
    assert new_code.min_request_date(day) == old_code.min_request_date(day) == day + datetime.timedelta(days=7)


@pytest.mark.parametrize(("team", "expected"), [("CONSTRUCTION", True), ("SHIPMENT", False), ("", False), (None, False)])
def test_시공팀_계정인가(team, expected) -> None:
    user = SimpleNamespace(team=team)
    assert new_code.is_construction_user(user) is old_code.is_construction_user(user) is expected


@pytest.mark.parametrize(("name", "username", "expected"), [
    ("가짜기사", "", WORKERS[2]), ("", "가짜기사", WORKERS[2]), ("가짜 둘", None, WORKERS[3]), ("없는이", "nobody", None),
    ("", "", None), (None, None, None),
])
def test_로그인한_사람과_맞는_시공자(name, username, expected) -> None:
    user = SimpleNamespace(name=name, username=username)
    assert new_code.match_worker(user, WORKERS) == old_code.match_worker(user, WORKERS) == expected


def test_시공자_목록이_비었으면_맞는_사람이_없다() -> None:
    assert new_code.match_worker(SimpleNamespace(name="가짜기사", username="x"), []) is None


TODAY = datetime.date(2026, 12, 16)


def _dates_outcome(code, raw):
    try:
        return code.parse_dates(raw, TODAY)
    except code.DayoffError as refused:
        return refused.status_code, refused.message


@pytest.mark.parametrize(("raw", "expected"), [
    ([" 2026-12-24 ", "2026-12-23", "2026-12-24"], ["2026-12-23", "2026-12-24"]),
    (["2026-12-23", "2027-12-17"], ["2026-12-23", "2027-12-17"]),
    (["2026-12-23", "2027-12-18"], (400, new_code.MSG_TOO_FAR)),
    (["2027-01-20", "2026-12-22", "2027-02-01"], (400, new_code.MSG_TOO_SOON)),
    (["2026-12-23", None], (400, new_code.MSG_BAD_DATE)),
])
def test_여러_날을_섞은_신청(raw, expected) -> None:
    """하나만 너무 이르거나 멀어도 모두 거절한다."""
    assert _dates_outcome(new_code, raw) == _dates_outcome(old_code, raw) == expected


def test_달마다_세는_날() -> None:
    """거절하거나 취소한 신청은 세지 않고, 시각이 붙은 날짜와 겹친 날은 하루로 센다."""
    requests = [
        SimpleNamespace(status="APPROVED", dates=["2026-12-28", "2026-12-27"]),
        SimpleNamespace(status="WAITING", dates=["2026-12-28", "2026-12-29T00:00", "2027-01-02"]),
        SimpleNamespace(status="REJECTED", dates=["2026-12-30"]),
        SimpleNamespace(status="CANCELED", dates=["2026-12-31"]),
        SimpleNamespace(status="WAITING", dates=None),
    ]
    off_dates = ["2026-12-27T00:00", "", None]
    counts = new_code.month_counts(off_dates, requests)
    assert counts == old_code.month_counts(off_dates, requests)
    assert counts == {"2026-12": {"approved": 2, "waiting": 1}, "2027-01": {"approved": 0, "waiting": 1}}


@pytest.mark.parametrize(("today", "expected"), [
    ((2026, 1, 31), (2026, 2, 28)), ((2026, 10, 1), (2026, 11, 30)), ((2026, 11, 30), (2026, 12, 31)),
    ((2026, 12, 16), (2027, 1, 31)),
])
def test_다음_달_마지막_날(today, expected) -> None:
    day = datetime.date(*today)
    assert new_code._next_month_end(day) == old_code._next_month_end(day) == datetime.date(*expected)
