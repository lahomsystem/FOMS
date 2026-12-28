"""실측 현황을 여는 사람과 그 사람이 고른 것."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

from foms.areas.measure.schemas.filters import MeasurementDashboardFilters


@dataclass(frozen=True)
class Look:
    """실측 현황을 한 번 여는 일.

    Attributes:
        mine: '내 것만'이 켜져 있으면 참으로 치는 값. 화면 틀에도 그대로 넘긴다.
        partner_org: 협력사 사람이 볼 때 그 협력사 이름. 우리 직원이면 빈 글자.
        focus_order_id: 날짜와 상관없이 맨 위에 보여 줄 주문.
        wide: PC 표의 펼친 줄과 태블릿 카드를 그리는 화면인가.
        phone: 휴대폰 카드를 그리는 화면인가.
    """

    filters: MeasurementDashboardFilters
    today: datetime.date
    user: Any
    mine: Any
    partner_org: str
    focus_order_id: int | None
    wide: bool
    phone: bool

    @property
    def today_date(self) -> str:
        return self.today.strftime('%Y-%m-%d')
