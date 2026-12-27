"""달을 앞뒤로 옮기고 달 사이 거리를 센다."""

from __future__ import annotations

import datetime

# 달 이동 범위(오늘 기준 앞뒤 개월). 모집단이 '완료 60일 이내'라 먼 과거는 숫자가 줄어든다.
_CAL_MONTH_SPAN = 12


def _month_gap(a: datetime.date, b: datetime.date) -> int:
    return (a.year - b.year) * 12 + (a.month - b.month)


def _shift_month(first: datetime.date, delta: int) -> datetime.date:
    index = first.year * 12 + (first.month - 1) + delta
    return datetime.date(index // 12, index % 12 + 1, 1)


def _month_first(month: str | None, today: datetime.date) -> datetime.date:
    """'YYYY-MM' → 그 달 1일. 형식 오류·오늘 기준 ±12개월 밖이면 이번 달."""
    this_month = today.replace(day=1)
    try:
        year, mon = (int(part) for part in str(month or "").split("-"))
        first = datetime.date(year, mon, 1)
    except (TypeError, ValueError):
        return this_month
    return first if abs(_month_gap(first, this_month)) <= _CAL_MONTH_SPAN else this_month
