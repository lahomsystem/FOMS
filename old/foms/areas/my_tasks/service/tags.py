"""시공일이 지난 줄에 붙일 딱지."""

from __future__ import annotations

import datetime

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Tag
from foms.areas.my_tasks.service.days import next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.road import now_step
from foms.areas.my_tasks.service.stages import in_production
from foms.services.orders.glance_rules import man_label

__all__ = ["missed_tags"]

_LEFT = {
    "drawing": "도면 작업 중",
    "confirm": "고객컨펌 전",
    "build": "시공 완료 전",
}


def missed_tags(got: Gathered, one: MineOrder, won: int) -> list[Tag]:
    """시공일이 지난 주문에 남은 일. 아직 안 끝난 단계 하나와 남은 잔금이다.

    Args:
        won: 남은 잔금(원).
    """
    step = now_step(one)
    if step == "production":
        left = "출고 전" if in_production(one) else "생산 전"
    elif step == "measure":
        left = _measuring(got, one)
    else:
        left = _LEFT[step] if step else ""
    return [("risk", text) for text in (left, f"잔금 {man_label(won)}" if won else "") if text]


def _measuring(got: Gathered, one: MineOrder) -> str:
    """실측하러 갈 날. 그날이 지났으면 [실측 완료]를 아직 안 누른 것이다."""
    days = got.days[one.id].measurement
    coming = next_day(days, got.today.isoformat())
    if coming:
        when = datetime.date.fromisoformat(coming)
        return f"실측 {when.month}/{when.day}"
    return "실측 완료 전" if days or one.self_measured else "실측일 미정"
