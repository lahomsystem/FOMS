"""출고 스케줄을 보고 긴급 시공을 안내하는 칸 — 날짜별 출고 여유만 읽는다(DB 읽기만 · 손님 · 주문 정보 없음).

설계서 2026-12-06-cs-shipment-schedule-read(사장님 12-05 · 12-06 — "출고스케줄을 ai가 파악 후 안내" · "시공팀 4팀 이상 남은 날로" → 12-06 다시
"시공팀은 거의 1~2일 전에 지정 되므로 의미가 없고, 자수로 40이상 남은 날만 가능" · "가능 해 보인다 … 정확안 안내는 실측 당일 담당플래너가 실시간 확인 후 안내" · "영업일로 2~3일" · 뺄 지역 "가평, 양평, 연천, 이천, 포천" + 여주 · 평택 · 안성(12-06 질문 창)).
새 관리 칸 :data:`.onto_settings.SCHEDULE_FIELD`(처음 끔)가 켜지고 손님 글에 빠른 시공 말(:func:`asks_fast`)이 있는 차례만
:mod:`.drafting_pass` 가 부른다. 끄면 이 모듈은 불리지 않는다(두뇌 재료 · 검사는 글자까지 그대로).

- **읽는 것**: 출고 화면과 같은 셈(:func:`foms.services.orders.calendar_company_load.remaining_units_by_day`)의 날짜별 남은 자수
  (휴무 팀은 이미 빠진 값). **여유 있는 날** = 일요일 · 공휴일이 아니고 남은 자수가 :data:`MIN_UNITS_LEFT` 자 이상인 날.
  남은 시공팀 수는 보지 않는다(시공팀은 1 ~ 2일 전에야 지정돼 거의 줄지 않는다 — 사장님 12-06).
- **가장 빠른 날**: 오늘(실측을 아직 안 했으니 실측은 빨라야 다음 영업일) 기준 실측 뒤 영업일 :data:`URGENT_BUSINESS_DAYS` 일째 —
  사장님 답 '2 ~ 3일' 가운데 늦은 쪽으로 약속한다.
- **지역**(:func:`region_of`): 서울 · 인천 · 경기 가운데 뺄 지역(:data:`FAR_PLACES`)이 아닌 곳만 수도권. 글에 지역이 없으면 '모름' —
  두뇌가 먼저 여쭌다.
- **두뇌에 주는 줄**: 날짜 이름뿐이다(남은 자수는 싣지 않는다 — 회사 사정 숫자가 손님에게 나가지 않게). 남은 자수는
  직원 참고 줄(:attr:`UrgentRead.note`)에만 적는다.
- **검사**: 두뇌가 짚어도 되는 날은 :attr:`UrgentRead.days` 뿐이고, 그 날도 '가능해 보입니다' 꼴일 때만 지난다
  (:func:`.checks_rules.soft_day_ok` — '가능합니다' 확답은 지금처럼 막는다).
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from typing import Any, Optional, Sequence

from foms.services.common.business_calendar import add_business_days, get_holidays_kr
from foms.services.orders.calendar_company_load import remaining_units_by_day

__all__ = ["FAR_PLACES", "MIN_UNITS_LEFT", "REGION_CAPITAL", "REGION_OUTSIDE", "REGION_UNKNOWN", "SCHEDULE_HEAD",
           "URGENT_BUSINESS_DAYS", "WINDOW_DAYS", "UrgentRead", "asks_fast", "free_days", "read_urgent", "region_of"]

MIN_UNITS_LEFT = 40
URGENT_BUSINESS_DAYS = 3
WINDOW_DAYS = 14
_SUNDAY = 6
_WEEKDAYS = "월화수목금토일"
REGION_CAPITAL, REGION_OUTSIDE, REGION_UNKNOWN = "capital", "outside", "unknown"
#: 긴급 시공에서 빼는 경기 외곽(사장님 12-06 — 김포 본사에서 먼 곳 다섯 + 질문 창에서 여주 · 평택 · 안성. 사장님 말씀 없이 더하지 않는다).
FAR_PLACES: tuple[str, ...] = ("가평", "양평", "연천", "이천", "포천", "여주", "평택", "안성")
#: 수도권으로 읽는 이름(시 · 도 이름과 흔히 쓰는 시 · 구 이름 — 다른 시 · 도와 겹치는 '광주' · 중구 · 동구 · 서구 · 남구 · 북구는 넣지 않는다).
_CAPITAL_PLACES: tuple[str, ...] = (
    "서울", "인천", "경기", "수원", "성남", "분당", "판교", "고양", "일산", "용인", "부천", "안산", "안양", "남양주", "화성", "동탄",
    "의정부", "시흥", "파주", "광명", "김포", "군포", "오산", "구리", "의왕", "하남", "과천", "양주", "동두천",
    "강남", "강동", "강북", "강서", "관악", "광진", "구로", "금천", "노원", "도봉", "동대문", "동작", "마포", "서대문", "서초", "성동",
    "성북", "송파", "양천", "영등포", "용산", "은평", "종로", "중랑", "미추홀", "연수구", "남동구", "부평", "계양", "검단", "송도",
    "청라", "영종",
)
#: 수도권 밖으로 읽는 시 · 도 이름.
_OTHER_PLACES: tuple[str, ...] = (
    "부산", "대구", "대전", "울산", "세종", "강원", "충북", "충남", "충청", "전북", "전남", "전라", "경북", "경남", "경상", "제주",
    "광주광역시",
)
#: 빠른 시공을 묻는 말.
_FAST = re.compile(r"긴급|급하|급해|급한|빠른\s?시공|빨리\s?시공|최대한\s?빨리|가장\s?빠른|당겨|앞당|다음\s?날\s?(?:바로\s?)?시공|이틀\s?(?:뒤|후|안|내)"
                   r"|바로\s?시공|빠르게\s?시공|시공.{0,8}빨리")
SCHEDULE_HEAD = ("출고 스케줄(회사 출고 화면에서 코드가 읽은 값 — 손님이 빠른 시공을 물어 읽었다. 긴급 시공은 수도권이고 출고 여유가 "
                 "있을 때만 된다):")
_SAY = ("- 여유가 있는 날을 짚을 때는 '현재 출고 일정상 ○월 ○일 시공은 가능해 보입니다. 정확한 일정은 실측 당일 담당 플래너가 "
        "실시간으로 확인한 뒤 안내드립니다.'처럼 쓴다. '가능합니다'라고 확답하지 않는다. 승인 지식의 긴급 시공 방법도 같이 안내한다.")
_ONLY = "- 아래에 없는 날짜는 짚지 않는다. 손님이 물은 날이 여유 없는 날이면 어렵다고 답하고 가장 빠른 여유 있는 날을 알린다."


@dataclass(frozen=True)
class UrgentRead:
    """한 번 읽은 결과 — 두뇌에 줄 줄 · 두뇌가 짚어도 되는 날 · 직원 참고 줄(남은 자수 — 직원만 본다)."""

    lines: tuple[str, ...]
    days: tuple[datetime.date, ...] = ()
    note: str = ""


def asks_fast(texts: Sequence[str]) -> bool:
    """손님 글에 빠른 시공을 묻는 말이 있나."""
    return bool(_FAST.search(" ".join(text for text in texts if isinstance(text, str))))


def region_of(texts: Sequence[str]) -> str:
    """손님 글의 지역 — 뺄 지역 · 다른 시 · 도면 밖, 수도권 이름이 있으면 수도권, 없으면 모름."""
    body = " ".join(text for text in texts if isinstance(text, str))
    if any(name in body for name in (*FAR_PLACES, *_OTHER_PLACES)):
        return REGION_OUTSIDE
    return REGION_CAPITAL if any(name in body for name in _CAPITAL_PLACES) else REGION_UNKNOWN


def _name(day: datetime.date) -> str:
    return f"{day.month}월 {day.day}일({_WEEKDAYS[day.weekday()]})"


def free_days(session: Any, today: datetime.date) -> tuple[list[datetime.date], list[datetime.date], dict[str, int]]:
    """(여유 있는 날, 여유 없는 날, 날짜별 남은 자수) — 가장 빠른 날부터 :data:`WINDOW_DAYS` 일 안. 일요일 · 공휴일은 어느 쪽에도
    넣지 않는다(시공이 없는 날). 출고 설정이 비어 있으면 모두 빈 값."""
    first = add_business_days(add_business_days(today, 1), URGENT_BUSINESS_DAYS)
    last = today + datetime.timedelta(days=WINDOW_DAYS)
    left = remaining_units_by_day(session, first, last) if first <= last else {}
    free: list[datetime.date] = []
    full: list[datetime.date] = []
    units: dict[str, int] = {}
    for offset in range((last - first).days + 1):
        day = first + datetime.timedelta(days=offset)
        row = left.get(day.isoformat())
        if row is None or day.weekday() == _SUNDAY or day.isoformat() in get_holidays_kr(day.year):
            continue
        units[day.isoformat()] = int(row["left"])
        (free if int(row["left"]) >= MIN_UNITS_LEFT else full).append(day)
    return free, full, units


def read_urgent(session: Any, texts: Sequence[str], *, today: datetime.date) -> Optional[UrgentRead]:
    """손님 글 → 출고 스케줄 칸(빠른 시공 말이 없으면 ``None`` — 읽지 않는다)."""
    if not asks_fast(texts):
        return None
    region = region_of(texts)
    if region == REGION_OUTSIDE:
        return UrgentRead((SCHEDULE_HEAD, "- 이 손님 지역은 긴급 시공이 되는 수도권이 아니다 — 긴급 시공은 어렵다고 답하고 보통 일정을 "
                                          "안내한다."))
    if region == REGION_UNKNOWN:
        return UrgentRead((SCHEDULE_HEAD, "- 손님 지역을 아직 모른다 — 긴급 시공은 수도권만 되므로 설치 지역(시 · 구)부터 한 번 여쭌다. "
                                          "날짜는 아직 짚지 않는다."))
    free, full, units = free_days(session, today)
    if not units:
        return UrgentRead((SCHEDULE_HEAD, "- 출고 스케줄을 읽지 못했다 — 날짜를 짚지 말고 긴급 시공 방법만 안내한 뒤 넘긴다."))
    lines = [SCHEDULE_HEAD, _SAY, _ONLY,
             "- 가장 빠른 날은 실측 뒤 영업일 기준 2 ~ 3일이다(실측을 아직 안 했으면 아래 첫 날보다 빠를 수 없다).",
             "출고 여유가 있는 날: " + (" · ".join(_name(day) for day in free) if free else "앞 2주 안에는 없다"),
             "출고 여유가 없는 날: " + (" · ".join(_name(day) for day in full) if full else "없다")]
    note = "출고 스케줄(남은 자수): " + " · ".join(f"{day[5:]} {count}자" for day, count in sorted(units.items()))
    return UrgentRead(tuple(lines), tuple(free), note)
