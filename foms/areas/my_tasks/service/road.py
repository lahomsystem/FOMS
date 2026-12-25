"""주문이 실측 → 도면 → 고객컨펌 → 생산 → 시공 가운데 어디까지 왔는지."""

from __future__ import annotations

import datetime

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Step, StepKey
from foms.areas.my_tasks.service.ages import kst_text, server_moment
from foms.areas.my_tasks.service.days import next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.stages import (
    before_drawing,
    being_drawn,
    drawing_arrived,
    in_production,
    is_built,
    to_be_built,
)
from foms.services.common.business_calendar import add_business_days
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.orders.as_drawing import STATUS_CONFIRMED
from foms.services.orders.drawing_customer_send import drawing_round_info

__all__ = ["now_step", "steps"]

_ROAD: tuple[StepKey, ...] = ("measure", "drawing", "confirm", "production", "build")

#: 시공일에 맞추려면 며칠 전까지 끝나야 하는지. 쉬는 날은 빼고 센다.
_LEAD: dict[StepKey, int] = {"measure": 4, "drawing": 3, "confirm": 2, "production": 1}


def now_step(one: MineOrder) -> StepKey | None:
    """지금 걸려 있는 단계. 시공이 끝났거나 어디까지 왔는지 모르면 `None` 이다.

    실측을 마쳤다고 누르기 전에 도면이 오기도 해서, 단계보다 도면 상태를 먼저 본다.
    """
    if drawing_arrived(one):
        return "confirm"
    if being_drawn(one):
        return "production" if one.drawn == STATUS_CONFIRMED else "drawing"
    if before_drawing(one):
        return "measure"
    if in_production(one):
        return "production"
    return "build" if to_be_built(one) else None


def steps(got: Gathered, one: MineOrder, due: str, note: str) -> list[Step]:
    """다섯 단계의 모습.

    Args:
        due: 시공일. 아직 없으면 빈 글이다.
        note: 지금 단계에 적을 글.
    """
    reached = _reached(got, one, due)
    limits = _limits(due)
    rows = []
    for place, key in enumerate(_ROAD):
        is_now = place == reached
        by = limits.get(key)
        rows.append(
            Step(
                key=key,
                state="done" if place < reached else "now" if is_now else "todo",
                day=_day(got, one, key, due, is_done=place < reached),
                by=by.isoformat() if by else "",
                late=max((got.today - by).days, 0) if by and is_now else 0,
                note=note if is_now else "",
            )
        )
    return rows


def _reached(got: Gathered, one: MineOrder, due: str) -> int:
    """지금 단계의 차례. 모두 끝났으면 단계 수이고, 어디까지 왔는지 모르면 -1 이다.

    시공이 끝났다는데 갈 날이 또 있으면 다시 시공하러 가는 것이라 시공만 남은 것으로 본다.
    """
    key = now_step(one)
    if key is not None:
        return _ROAD.index(key)
    if not is_built(one):
        return -1
    is_today = due == got.today.isoformat() and due in got.days[one.id].installed
    return len(_ROAD) if is_today else _ROAD.index("build")


def _limits(due: str) -> dict[StepKey, datetime.date]:
    """단계마다 끝나야 하는 날. 시공일이 없으면 비어 있다."""
    if not due:
        return {}
    build_day = datetime.date.fromisoformat(due)
    return {key: add_business_days(build_day, -lead) for key, lead in _LEAD.items()}


def _day(got: Gathered, one: MineOrder, key: StepKey, due: str, *, is_done: bool) -> str:
    """끝난 단계는 끝난 날, 실측과 시공은 가기로 한 날. 남은 기록이 없으면 빈 글이다."""
    if key == "build":
        return due
    if key == "measure":
        return _measuring_day(got, one, is_done=is_done)
    if not is_done:
        return ""
    doc = got.orders[one.id].structured_data
    if key == "drawing":
        return kst_text(parse_datetime_utc(drawing_round_info(doc).round_at))[:10]
    if key == "confirm":
        return kst_text(server_moment(doc.get("drawing_confirmed_at")))[:10]
    # 시공 단계가 된 날이 생산을 마친 날이다. 시공까지 끝난 주문에는 남아 있지 않다.
    return kst_text(parse_datetime_utc(one.stage_at))[:10] if to_be_built(one) else ""


def _measuring_day(got: Gathered, one: MineOrder, *, is_done: bool) -> str:
    """실측한 날이나 실측하러 갈 날. 자가실측이라 날이 없으면 지금 단계가 된 날이다."""
    days, today = got.days[one.id].measurement, got.today.isoformat()
    went = max((day for day in days if day <= today), default="")
    if is_done:
        return went
    if one.self_measured:
        return kst_text(parse_datetime_utc(one.stage_at))[:10]
    return next_day(days, today) or went
