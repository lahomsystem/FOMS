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
