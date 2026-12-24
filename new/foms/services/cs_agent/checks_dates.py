"""보내기 전 검사의 '규칙에 맞는 시공 날짜' — 사장님 2026-12-05 '규칙에 맞으면 AI도 확답' · '규칙에 맞는 날만 통과'(원장 D333).

관리 칸 '규칙에 맞는 시공 날짜는 답하기'(:data:`.onto_settings.DATE_RULE_FIELD`, 처음 끔)가 켜졌을 때만 부르는 쪽이 오늘을
:func:`.checks.check_draft` 의 ``rule_dates_from`` 으로 넘긴다. 끄면 예전 그대로 — 초안 속 날짜와 날짜 확답은 확정 값(확인된 주문의
실측 · 시공 날)일 때만 지난다.

- **규칙에 맞는 날**: 일요일 · 공휴일이 아니고(토요일 시공은 된다 — 사장님 결정 10-28), 오늘부터 영업일로 :data:`MIN_BUSINESS_DAYS`
  일 이상 뒤인 날(실측 하루 + 실측 뒤 주말 · 공휴일을 뺀 5일). 그보다 이른 날은 지금처럼 막혀 사람에게 넘어간다.
- **달이 적힌 날짜만**('12월 20일' · '12/20' · '2026-12-20'): 달 없는 'N일에' · '내일' · '다음 주' 같은 말은 어느 날인지 코드가
  알 수 없어 규칙으로 통과시키지 않는다(:func:`.checks_rules.ruled_day`).
- 앞으로 :data:`HORIZON_DAYS` 일까지만 본다(해를 안 적은 날짜가 내년 같은 날로 읽히지 않게).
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
