"""초안에서 말해도 되는 시공 날짜를 계산한다.

- 되는 날: 오늘부터 영업일로 `MIN_BUSINESS_DAYS` 일 이상 지난 날 가운데 일요일과 공휴일이 아닌 날이다. 토요일은 된다.
- `HORIZON_DAYS` 일 뒤까지만 본다. 해를 적지 않은 날짜가 내년의 같은 날로 읽히지 않게 하려는 것이다.
"""

from __future__ import annotations

import datetime

from foms.services.common.business_calendar import add_business_days, get_holidays_kr

__all__ = ["HORIZON_DAYS", "MIN_BUSINESS_DAYS", "rule_days"]
MIN_BUSINESS_DAYS = 6
HORIZON_DAYS = 180
_SUNDAY = 6


def rule_days(today: datetime.date) -> frozenset[tuple[int, int, int]]:
    """오늘 기준으로 규칙에 맞는 시공 날 (해, 달, 날) 모음(모듈 설명)."""
    first = add_business_days(today, MIN_BUSINESS_DAYS)
    out: set[tuple[int, int, int]] = set()
    for offset in range((first - today).days, HORIZON_DAYS + 1):
        day = today + datetime.timedelta(days=offset)
        if day.weekday() != _SUNDAY and day.isoformat() not in get_holidays_kr(day.year):
            out.add((day.year, day.month, day.day))
    return frozenset(out)
