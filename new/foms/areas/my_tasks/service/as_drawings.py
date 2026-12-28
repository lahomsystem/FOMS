"""도면팀이 보내서 확인을 기다리는 AS 도면."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.my_tasks.schemas import AsAction, AsDrawing
from foms.areas.my_tasks.service.ages import begun, kst_text
from foms.areas.my_tasks.service.days import by_day, near_day
from foms.areas.my_tasks.service.drawing_files import drawing_files
from foms.areas.my_tasks.service.drawing_rounds import last_request, open_as_round
from foms.areas.my_tasks.service.gather import Gathered
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.orders.as_drawing import STATUS_TRANSFERRED, round_no
from foms.services.orders.as_drawing_sent import last_transfer
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import Order

__all__ = ["as_drawings"]


def as_drawings(got: Gathered) -> list[AsDrawing]:
    """확인할 AS 도면. AS 방문일이 빠른 것부터 서고 미정은 맨 뒤다. 방문일이 지난 것은 뺀다.

    AS 는 시공일이 늘 지나 있어 방문일로 가른다. 방문일이 같으면 먼저 온 도면이 먼저다.
    """
    can, today = _can(got.user), got.today.isoformat()
    rows: list[tuple[float, AsDrawing]] = []
    for one in got.mine:
        if not one.as_open or one.as_drawing_status != STATUS_TRANSFERRED:
            continue
        visit = near_day(got.days[one.id].visits, today)
        if visit and visit < today:
            continue
        order = got.orders[one.id]
        now_round = open_as_round(order)
        if now_round is None or now_round.get("status") != STATUS_TRANSFERRED:
            continue
        sent = last_transfer(now_round) or {}
        came_at = parse_datetime_utc(sent.get("at"))
        rows.append((begun(came_at), _row(got, order, now_round, sent, came_at, visit, can)))
    rows.sort(key=lambda row: (by_day(row[1]["visit"]), row[0]))
    return [row for _, row in rows]


def _can(user: Any) -> list[AsAction]:
    """AS 도면은 담당을 따로 지정하지 않는다. 주문을 고칠 수 있으면 확인도 할 수 있다."""
    if evaluate_policy(POLICY_REGISTRY["ERP_EDIT"], user).allowed:
        return ["confirm", "revise"]
    return []


def _row(
    got: Gathered,
    order: Order,
    now_round: dict[str, Any],
    sent: dict[str, Any],
    came_at: datetime.datetime | None,
    visit: str,
    can: list[AsAction],
) -> AsDrawing:
    words = got.words[order.id]
    asked = str(last_request(now_round.get("history")).get("note") or "").strip()
    return AsDrawing(
        id=order.id,
        name=words.name,
        phone=words.phone,
        round=f"{round_no(order.structured_data, now_round)}차",
        came_at=kst_text(came_at),
        what=asked or str(now_round.get("memo") or "").strip(),
        visit=visit,
        files=drawing_files(sent.get("files")) or drawing_files(now_round.get("files")),
        can=can,
    )
