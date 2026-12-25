"""태블릿 · 휴대폰 화면이 날짜와 일정 종류를 읽는 약속(날짜 띠 길이 · 하루 줄 수 · 일정 종류 짝)."""

from __future__ import annotations

import datetime
import re
from typing import Any

from sqlalchemy.orm import aliased

from foms.services.orders.as_late_day import split_late_as_days
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.orders.schedule_row_kind import kind_pair_case
from foms.services.shipment_dashboard_helpers import visible_items_for_dates
from models import Order, OrderScheduleDate

STRIP_DAYS = 14
DAY_ROWS_CAP = 200
_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

#: 쿼리 A 와 한 문장(UNION ALL)으로 센 날짜 미정 집 수의 열쇠(날짜 자리에 들어가는 표식 — 날짜가 아니다, D43 a51).
UNDATED_KEY = "undated"

#: 첫 화면에 드는 일정 종류(D43 a52): 시공일(construction) + AS 방문일(as_visit).
_KINDS = ("construction", "as_visit")

#: 재시공 스위치가 켜졌을 때만 더하는 재방문 일정 종류 — 그날 시공 줄로 든다(설계서 2026-12-16-remake-one-item §5).
REMAKE_KIND = "remake_visit"


def schedule_kinds() -> tuple[str, ...]:
    """지금 읽을 일정 종류 — 스위치가 꺼지면 ``_KINDS`` 그대로(쿼리 모양이 예전과 같다)."""
    return _KINDS + (REMAKE_KIND,) if remake_enabled() else _KINDS


#: (주문, 날짜) 묶음 안에서 상태만 보는 주문 별칭 · 짝 조건 — 한 번만 만든다. 요청마다 ``aliased(Order)`` 를 새로 만들면
#: 별칭 열 적응(``corresponding_column``)을 매번 다시 해 식 만들기만 쿼리당 약 1ms 였다(로컬 실측).
#: 종류 짝 = AS 방문일은 AS 상태만, 시공일은 AS 아님 또는 본 흐름 열림(CASE 한 식 — 정본 ``schedule_row_kind``).
_PAIR_ORDER = aliased(Order)
_PAIR_JOIN = _PAIR_ORDER.id == OrderScheduleDate.order_id
_PAIR_KIND = kind_pair_case(OrderScheduleDate.kind, _PAIR_ORDER)
_PAIR_KIND_REMAKE = kind_pair_case(OrderScheduleDate.kind, _PAIR_ORDER, remake=True)  # 스위치 켜짐 — 재방문 갈래 하나 더


class _DayRow:
    """그날 하나의 줄 — ORM 주문을 감싸 그날 품목 · 줄 종류를 따로 든다(ORM 객체에 속성을 붙이지 않는다)."""

    __slots__ = ("order", "day", "shipment_visible_items", "schedule_row_is_as", "schedule_as_visit_too", "schedule_row_day",
                 "is_wish", "has_cons")

    def __init__(self, order: Any, day: str, *, has_cons: bool = True, has_as: bool = False, is_wish: bool = False) -> None:
        self.order = order
        self.is_wish = bool(is_wish)  # 협력사 희망일로 든 줄(우리 시공일 아직 없음) — 시간 글 · '희망' 배지가 다르다
        self.day = self.schedule_row_day = day  # 본 시공자 이름도 그날로 고른다(schedule_row_kind.ROW_DAY_ATTR)
        self.shipment_visible_items = visible_items_for_dates(order, target_date=day)
        # 짝이 맞은 시공 줄이 있으면 시공 줄(같은 날 AS 방문 줄도 있으면 "AS 방문도"), AS 방문 줄만이면 AS 줄.
        # 시공을 마친 뒤 AS 로 다시 가는 날(접수보다 뒤인 시공일)은 폰 시공 탭처럼 AS 줄이다(사장님 2026-12-23).
        self.has_cons = bool(has_cons)
        as_again = has_cons and not is_wish and not split_late_as_days(order, {day}, ())[0]
        self.schedule_row_is_as = bool(as_again or not has_cons)
        self.schedule_as_visit_too = bool(has_cons and has_as and not as_again)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.order, name)


def parse_day(value: Any) -> str | None:
    """``YYYY-MM-DD`` 이고 실제 날짜면 그대로, 아니면 None."""
    text = str(value or "").strip()
    if not _DATE_RE.match(text):
        return None
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return None
    return text


def strip_dates(today: datetime.date) -> list[str]:
    """오늘부터 ``STRIP_DAYS`` 일."""
    return [(today + datetime.timedelta(days=i)).isoformat() for i in range(STRIP_DAYS)]
