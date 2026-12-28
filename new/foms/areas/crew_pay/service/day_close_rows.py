"""일 마감한 날과 그날 굳혀 둔 내역을 읽는다."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from foms.core.settings import saved_setting, saved_settings

CLOSE_PREFIX = "installer_pay_day_close:"
ROWS_PREFIX = "installer_pay_day_rows:"
MSG_DAY_CLOSED = "일 마감한 날입니다. 고치려면 '일 보기'에서 일 마감을 먼저 풀어 주세요."


def _month_days(month: str) -> list[str]:
    last = calendar.monthrange(int(month[:4]), int(month[5:7]))[1]
    return [f"{month}-{n:02d}" for n in range(1, last + 1)]


def is_day_closed(db: Any, day: date) -> bool:
    value = saved_setting(db, CLOSE_PREFIX + day.isoformat(), fresh=True).value
    return isinstance(value, dict) and bool(value.get("closed"))


def closed_days(db: Any, month: str) -> dict[str, dict[str, Any]]:
    """그 달(``YYYY-MM``)에 일 마감한 날 → 마감한 사람 · 때 · 기사님마다의 지문. 푼 날은 없다."""
    found = saved_settings(db, [CLOSE_PREFIX + day for day in _month_days(month)])
    return {key[len(CLOSE_PREFIX):]: one.value for key, one in sorted(found.items())
            if isinstance(one.value, dict) and one.value.get("closed")}


def frozen_days(db: Any, month: str) -> dict[str, dict[str, Any]]:
    """그 달에 일 마감한 날 → ``{기사님 열쇠: {worker, day: 굳힌 그날 내역}}``. 푼 날은 없다."""
    found = saved_settings(db, [ROWS_PREFIX + day for day in _month_days(month)])
    return {key[len(ROWS_PREFIX):]: one.value["people"] for key, one in sorted(found.items())
            if isinstance(one.value, dict) and one.value.get("people")}
