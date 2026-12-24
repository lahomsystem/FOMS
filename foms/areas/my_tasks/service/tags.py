"""시공 줄에 붙일 딱지. 시공일까지 남은 일을 빠짐없이 적는다."""

from __future__ import annotations

import datetime
from typing import Literal

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Tag
from foms.areas.my_tasks.service.days import next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.stages import (
    before_done,
    before_drawing,
    being_drawn,
    drawing_arrived,
    is_built,
)
from foms.services.drawing_workbench_read_model import PRODUCTION_TAB_STAGE_CODES
from foms.services.orders.glance_rules import man_label
from foms.services.orders.schedule_row_kind import CONSTRUCTION_STAGE_CODES

__all__ = ["build_tags"]

#: 고객 컨펌이 끝난 도면 상태.
_CONFIRMED = "CONFIRMED"


def build_tags(got: Gathered, one: MineOrder, day: str, won: int) -> list[Tag]:
    """그날 시공하는 주문에 남은 일. 아직 안 끝난 단계 하나와 남은 잔금이고, 다 됐으면 끝났다고 적는다.

    시공일이 지났거나 사흘(쉬는 날 빼고) 안이면 급한 색(risk)이고, 그보다 멀면 살펴볼 색(warn)이다.
    시공이 끝났다는데 갈 날이 또 있는 주문은 무엇이 남았는지 알 수 없어 다 됐다고 적지 않는다.

    Args:
        won: 남은 잔금(원).
    """
    step = _unfinished(got, one, day)
    left = [text for text in (step, f"잔금 {man_label(won)}" if won else "") if text]
    if left:
        tone: Literal["risk", "warn"] = "risk" if day <= got.soon else "warn"
        return [(tone, text) for text in left]
    if is_built(one):
        return [("ok", "✓ 시공 완료")] if day <= got.today.isoformat() else []
    return [("ok", "✓ 확인 끝")] if before_done(one) else []


def _unfinished(got: Gathered, one: MineOrder, day: str) -> str:
    """시공일까지 거칠 단계 가운데 지금 걸려 있는 것. 뒤 단계는 앞 단계가 끝나야 하므로 적지 않는다."""
    if drawing_arrived(one):
        return "고객컨펌 전"
    if being_drawn(one):
        return "생산 전" if one.drawn == _CONFIRMED else "도면 작업 중"
    if before_drawing(one):
        return _measuring(got, one)
    tomorrow = (got.today + datetime.timedelta(days=1)).isoformat()
    if one.stage in PRODUCTION_TAB_STAGE_CODES and day <= tomorrow:
        return "출고 전"
    if one.stage in CONSTRUCTION_STAGE_CODES and day < got.today.isoformat():
        return "시공 완료 전"
    return ""


def _measuring(got: Gathered, one: MineOrder) -> str:
    """실측하러 갈 날. 그날이 지났으면 [실측 완료]를 아직 안 누른 것이다."""
    days = got.days[one.id].measurement
    coming = next_day(days, got.today.isoformat())
    if coming:
        when = datetime.date.fromisoformat(coming)
        return f"실측 {when.month}/{when.day}"
    return "실측 완료 전" if days or one.self_measured else "실측일 미정"
