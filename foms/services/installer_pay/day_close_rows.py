"""설치 시공비 — 일 마감을 적어 둔 줄 읽기(사장님 12-27 "데일리 마감 할 수 있게").

``system_settings`` 표에 하루마다 두 줄을 둔다. 표를 새로 만들지 않는다.
- ``installer_pay_day_close:2026-12-27`` — ``{closed, at, by, by_name, people: {기사님 열쇠: {worker, print}}}``. 푼 날은 ``closed`` 가 False.
- ``installer_pay_day_rows:2026-12-27`` — 기사님 폰에 보일 굳힌 내역. 회계 화면은 읽지 않아서 따로 뒀다.

쓰기 · 판정은 :mod:`day_closing` 이 한다. 줄 입력(:mod:`entries`)이 이 파일만 읽도록 뺐다(서로 부르지 않게).
"""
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
