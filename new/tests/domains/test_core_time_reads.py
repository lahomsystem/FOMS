"""시각 글을 읽는 꼴과 시간대를 붙이는 규칙. 여러 화면이 이 값으로 날을 가른다."""

from __future__ import annotations

import datetime
from typing import Any

import pytest

from foms.core import clock, time_kst
from foms.services import datetime_kst

UTC = datetime.timezone.utc
KST = datetime.timezone(datetime.timedelta(hours=9))


@pytest.mark.parametrize("written, read", [
    ("2026-12-28", datetime.datetime(2026, 12, 28, tzinfo=UTC)),
    ("2026-12-28T10:20:30", datetime.datetime(2026, 12, 28, 10, 20, 30, tzinfo=UTC)),
    ("2026-12-28T10:20:30.5", datetime.datetime(2026, 12, 28, 10, 20, 30, 500000, tzinfo=UTC)),
    (" 2026-12-28 10:20 ", datetime.datetime(2026, 12, 28, 10, 20, tzinfo=UTC)),
    ("2026-1-5 1:2", datetime.datetime(2026, 1, 5, 1, 2, tzinfo=UTC)),
    ("2026-1-5 1:2:3", datetime.datetime(2026, 1, 5, 1, 2, 3, tzinfo=UTC)),
    ("2026-12-28T10:20:30Z", datetime.datetime(2026, 12, 28, 10, 20, 30, tzinfo=UTC)),
    ("2026-12-28T10:20:30+09:00", datetime.datetime(2026, 12, 28, 10, 20, 30, tzinfo=KST)),
    ("2026-02-30", None), ("오늘", None), ("  ", None), ("", None), (None, None), (0, None),
], ids=repr)
def test_written_time_is_read(written: Any, read: datetime.datetime | None) -> None:
    assert time_kst.parse_datetime_utc(written) == read


def test_time_without_zone_is_utc_unless_told_otherwise() -> None:
    at = datetime.datetime(2026, 12, 28, 10, 20)
    assert time_kst.parse_datetime_utc(at) == at.replace(tzinfo=UTC)
    assert time_kst.parse_datetime_utc(at, assume_utc_if_naive=False) == at.replace(tzinfo=KST)
    assert time_kst.format_datetime_kst(at, "%m/%d %H:%M %Z") == "12/28 19:20 KST"


def test_today_and_now_are_in_korea() -> None:
    now = time_kst.now_kst()
    assert (now.utcoffset(), now.tzname()) == (datetime.timedelta(hours=9), "KST")
    assert time_kst.get_today_kst() - now.date() in (datetime.timedelta(0), datetime.timedelta(1))


def test_old_name_is_the_same_module() -> None:
    """몸이 두 벌이면, 시험이 오늘을 바꿔 끼워도 한쪽만 바뀐다."""
    assert datetime_kst is time_kst
    assert clock.get_today_kst is time_kst.get_today_kst
