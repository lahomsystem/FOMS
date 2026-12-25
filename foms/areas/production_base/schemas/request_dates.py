"""시공일 글과 쉬는 날을 날짜로 읽는다. 요청 하나에서 같은 글자는 한 번만 바꾼다.

생산 홈은 주문마다 같은 날짜 글을 여러 번 읽고, 늦음을 판정할 때마다 한 해의 쉬는 날을 모두 읽는다.
답은 ``construction_dates`` · ``business_calendar`` 의 같은 이름 함수와 같다.
"""
from __future__ import annotations

import datetime
from typing import Any

from foms.core.memo import once_per_request
from foms.services.common import business_calendar
from foms.services.orders import construction_dates
from foms.services.orders.drawing_confirm_partial import active_items

#: "두 번"처럼 읽히게 하는 셈말. 표에 없는 수는 숫자로 적는다.
_COUNT_WORDS = {2: "두", 3: "세", 4: "네", 5: "다섯"}


def split_date_text(raw: Any) -> list[str]:
    """쉼표로 이은 날짜 글을 ``YYYY-MM-DD`` 목록으로 바꾼다. 부른 쪽이 고쳐도 되게 늘 새 목록을 준다."""
    if not isinstance(raw, str):
        return construction_dates.split_date_text(raw)
    kept: dict[str, list[str]] = once_per_request("production_base.date_texts", dict)
    if raw not in kept:
        kept[raw] = construction_dates.split_date_text(raw)
    return list(kept[raw])


def order_construction_dates(sd: Any) -> list[str]:
    """주문 칸(``schedule.construction.date``)의 시공일 목록."""
    schedule = sd.get("schedule") if isinstance(sd, dict) else None
    construction = schedule.get("construction") if isinstance(schedule, dict) else None
    return split_date_text(construction.get("date")) if isinstance(construction, dict) else []


def all_construction_dates(sd: Any) -> list[str]:
    """주문 칸과 취소 안 된 제품 칸의 시공일 전부(정렬 · 중복 제거)."""
    if not isinstance(sd, dict):
        return []
    found = set(order_construction_dates(sd))
    for item in active_items(sd):
        found.update(split_date_text(item.get("construction_date")))
    return sorted(found)


def production_split_note(sd: Any) -> str:
    """[제작 완료] 확인 창의 한 줄. 서로 다른 시공일이 둘 이상일 때만 있고 아니면 빈 글이다."""
    days = all_construction_dates(sd)
    if len(days) < 2:
        return ""
    count = _COUNT_WORDS.get(len(days), str(len(days)))
    labels = " · ".join(construction_dates.short_date_label(day) for day in days)
    return f"시공일이 {labels} {count} 번이에요. 제품이 모두 제작됐나요?"


def business_days_between(start: datetime.date, end: datetime.date) -> int:
    """start 다음날부터 end 까지 일하는 날 수. end 가 앞이면 음수다."""
    if start == end:
        return 0
    lower, upper = min(start, end), max(start, end)
    full_weeks, rest = divmod((upper - lower).days, 7)
    first = lower.weekday()
    weekdays = full_weeks * 5 + sum((first + offset) % 7 < 5 for offset in range(1, rest + 1))
    holidays = sum(
        lower < day <= upper for year in range(lower.year, upper.year + 1) for day in _weekday_holidays(year)
    )
    return (weekdays - holidays) if end > start else (holidays - weekdays)


def _weekday_holidays(year: int) -> list[datetime.date]:
    """그해 쉬는 날 가운데 평일인 날. 쉬는 날 표가 다른 것으로 바뀌었으면 다시 읽는다."""
    table = business_calendar.get_holidays_kr(year)
    kept: dict[int, tuple[Any, list[datetime.date]]] = once_per_request("production_base.holidays", dict)
    if year not in kept or kept[year][0] is not table:
        days = [datetime.date.fromisoformat(text) for text in table]
        kept[year] = (table, [day for day in days if day.weekday() < 5])
    return kept[year][1]
