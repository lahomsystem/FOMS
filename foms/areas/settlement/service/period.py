"""정산 화면의 조회 기간을 읽고, 견줄 직전 기간을 정한다.

달은 일련번호(년 × 12 + 월 - 1)로 셈한다. 해가 바뀌어도 더하고 빼기만 하면 된다.
"""

from __future__ import annotations

import calendar
import datetime
import re
from typing import Any, NamedTuple

__all__ = [
    "MAX_RANGE_DAYS",
    "Period",
    "day_to_date",
    "month_bounds",
    "month_keys",
    "parse_day_range",
    "recent_month_keys",
    "resolve_period",
    "week_key",
]

#: 날짜로 고를 수 있는 가장 긴 구간. 윤년의 '올해'(1월 1일~12월 31일)까지 들어간다.
MAX_RANGE_DAYS = 366
#: 달로 고를 수 있는 가장 긴 구간.
_MAX_RANGE_MONTHS = 12

_MONTH_FORM = re.compile(r"^\d{4}-\d{2}$")
_DAY_FORM = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Period(NamedTuple):
    """조회 구간과 견줄 직전 구간. 네 날짜 모두 그날을 포함한다."""

    start: datetime.date
    end: datetime.date
    prev_start: datetime.date
    prev_end: datetime.date


def resolve_period(month_from: Any, month_to: Any, date_from: Any, date_to: Any) -> Period:
    """조회 구간과 견줄 직전 구간을 정한다. 날짜가 하나라도 오면 달은 보지 않는다.

    Raises:
        ValueError: 꼴이 틀렸거나 앞뒤가 뒤집혔거나 너무 길다. 글은 화면이 그대로 보여 준다.
    """
    if date_from is not None or date_to is not None:
        start, end = parse_day_range(date_from, date_to)
    else:
        start, end = _parse_month_range(month_from, month_to)
    return Period(start, end, *_previous_span(start, end))


def parse_day_range(date_from: Any, date_to: Any) -> tuple[datetime.date, datetime.date]:
    """'YYYY-MM-DD' 두 개를 날짜로 바꾼다. 둘 다 있어야 한다.

    Raises:
        ValueError: 달력에 없는 날이거나 앞뒤가 뒤집혔거나 366일을 넘는다.
    """
    start = _parse_day(date_from, "date_from")
    end = _parse_day(date_to, "date_to")
    if start > end:
        raise ValueError(f"date_from 이 date_to 보다 뒤입니다: {date_from} > {date_to}")
    days = (end - start).days + 1
    if days > MAX_RANGE_DAYS:
        raise ValueError(f"조회 범위는 최대 {MAX_RANGE_DAYS}일입니다(요청 {days}일).")
    return start, end


def _parse_day(value: Any, field: str) -> datetime.date:
    """요청 값 하나를 날짜로 바꾼다."""
    day = day_to_date(value) if isinstance(value, str) and _DAY_FORM.match(value) else None
    if day is None:
        raise ValueError(f"{field} 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: {value!r}")
    return day


def _parse_month_range(month_from: Any, month_to: Any) -> tuple[datetime.date, datetime.date]:
    """'YYYY-MM' 두 개를 첫 달 1일과 마지막 달 말일로 바꾼다."""
    first = _parse_month(month_from, "month_from")
    last = _parse_month(month_to, "month_to")
    if first > last:
        raise ValueError(f"month_from 이 month_to 보다 뒤입니다: {month_from} > {month_to}")
    months = last - first + 1
    if months > _MAX_RANGE_MONTHS:
        raise ValueError(f"조회 범위는 최대 {_MAX_RANGE_MONTHS}개월입니다(요청 {months}개월).")
    return _month_start(first), _month_end(last)


def _parse_month(value: Any, field: str) -> int:
    """요청 값 하나를 달 일련번호로 바꾼다."""
    if not isinstance(value, str) or not _MONTH_FORM.match(value):
        raise ValueError(f"{field} 은(는) 'YYYY-MM' 형식이어야 합니다: {value!r}")
    month = int(value[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"{field} 의 월이 1~12 범위를 벗어났습니다: {value!r}")
    return int(value[:4]) * 12 + month - 1


def _previous_span(start: datetime.date, end: datetime.date) -> tuple[datetime.date, datetime.date]:
    """바로 앞의 같은 길이 구간. 달 단위로 딱 떨어지면 같은 달 수만큼, 아니면 같은 날 수만큼 앞이다.

    '이번 달'은 날짜로 고르든 달로 고르든 지난달과 견주어야 한다.
    """
    first, last = _month_number(start), _month_number(end)
    if start.day == 1 and end == _month_end(last):
        return _month_start(first - (last - first + 1)), _month_end(first - 1)
    prev_end = start - datetime.timedelta(days=1)
    return prev_end - (end - start), prev_end


def month_bounds(day: datetime.date) -> tuple[datetime.date, datetime.date]:
    """그날이 든 달의 첫날과 마지막 날."""
    number = _month_number(day)
    return _month_start(number), _month_end(number)


def month_keys(start: datetime.date, end: datetime.date) -> list[str]:
    """두 날짜가 걸친 달을 'YYYY-MM' 으로 차례대로 낸다."""
    return [_month_key(number) for number in range(_month_number(start), _month_number(end) + 1)]


def recent_month_keys(end: datetime.date, count: int) -> list[str]:
    """`end` 가 든 달까지 거슬러 올라간 `count` 달을 'YYYY-MM' 으로 차례대로 낸다."""
    last = _month_number(end)
    return [_month_key(number) for number in range(last - count + 1, last + 1)]


def _month_number(day: datetime.date) -> int:
    return day.year * 12 + day.month - 1


def _month_key(number: int) -> str:
    return f"{number // 12:04d}-{number % 12 + 1:02d}"


def _month_start(number: int) -> datetime.date:
    return datetime.date(number // 12, number % 12 + 1, 1)


def _month_end(number: int) -> datetime.date:
    year, month = number // 12, number % 12 + 1
    return datetime.date(year, month, calendar.monthrange(year, month)[1])


def day_to_date(day_key: Any) -> datetime.date | None:
    """"YYYY-MM-DD" 를 날짜로 바꾼다. 달력에 없는 날이면 None 이다."""
    if not isinstance(day_key, str) or len(day_key) != 10:
        return None
    parts = (day_key[0:4], day_key[5:7], day_key[8:10])
    if not all(part.isdigit() for part in parts):
        return None
    year, month, day = (int(part) for part in parts)
    if not (datetime.MINYEAR <= year <= datetime.MAXYEAR and 1 <= month <= 12):
        return None
    if not 1 <= day <= calendar.monthrange(year, month)[1]:
        return None
    return datetime.date(year, month, day)


def week_key(day_key: str) -> str:
    """그날이 그 달의 몇째 주인지 "YYYY-MM-W1" 꼴로 낸다. 날짜가 아니면 빈 글자다.

    한 주는 월요일에 시작하고 1일이 든 주가 첫째 주다. 1일이 일요일이면 첫째 주는 하루뿐이다.
    """
    day = day_to_date(day_key)
    if day is None:
        return ""
    first_weekday = day.replace(day=1).weekday()
    week_no = (day.day + first_weekday - 1) // 7 + 1
    return f"{day.year:04d}-{day.month:02d}-W{week_no}"
