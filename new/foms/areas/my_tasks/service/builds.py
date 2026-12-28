"""고객마다 한 줄: 시공일과, 거기까지 가는 단계 가운데 어디까지 왔는지."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Build, Confirm
from foms.areas.my_tasks.service.days import next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.road import now_step, steps
from foms.areas.my_tasks.service.row_text import items_text
from foms.areas.my_tasks.service.stages import is_measuring
from foms.areas.my_tasks.service.step_notes import note_of
from foms.areas.my_tasks.service.undated import without_build_day
from foms.services.erp_permissions import can_edit_construction_schedule
from foms.services.erp_policy import STAGE_LABELS, get_stage
from foms.services.orders.glance_rules import man_label
from foms.services.orders.quest_approve_authz import quest_approve_allowed
from foms.services.orders.quest_transition_service import find_stage_quest_for_approve

__all__ = ["builds", "late_count", "unbuilt"]

_MEASURE = "MEASURE"


def builds(got: Gathered, confirms: Sequence[Confirm], left: Mapping[int, int]) -> list[Build]:
    """시공하러 갈 날이 남은 주문. 시공일이 빠른 것부터 서고, 날이 여럿이면 가장 가까운 날로 한 줄이다.

    Args:
        confirms: 할 일의 고객 컨펌 줄.
        left: 주문마다 남은 잔금(원).
    """
    asked = {row["id"]: row for row in confirms}
    rows = []
    for one in got.mine:
        due = next_day(got.days[one.id].construction, got.today.isoformat())
        if due:
            rows.append(_row(got, one, due, asked.get(one.id), left.get(one.id, 0)))
    return sorted(rows, key=lambda row: (row["due"], row["id"]))


def unbuilt(got: Gathered, confirms: Sequence[Confirm]) -> list[Build]:
    """시공일을 아직 못 잡은 주문. 실측을 다녀온 것이 먼저이고 실측일도 없는 것이 뒤다."""
    asked = {row["id"]: row for row in confirms}
    return [_row(got, one, "", asked.get(one.id), 0) for one in without_build_day(got)]


def late_count(rows: Sequence[Build]) -> int:
    """지금 단계가 늦은 주문의 수."""
    return sum(any(step["late"] for step in row["steps"]) for row in rows)


def _row(got: Gathered, one: MineOrder, due: str, asked: Confirm | None, won: int) -> Build:
    words = got.words[one.id]
    return Build(
        id=one.id,
        name=words.name,
        phone=words.phone,
        item=items_text(got, one.id),
        address=words.address,
        due=due,
        also=[day for day in got.days[one.id].construction if day > due] if due else [],
        soon=bool(due) and due <= got.soon,
        balance=man_label(won) if won else "",
        steps=steps(got, one, due, note_of(got, one, due, asked)),
        can_measure=_can_measure(got, one),
        can_set=not due and can_edit_construction_schedule(got.user),
    )


def _can_measure(got: Gathered, one: MineOrder) -> bool:
    """[실측 완료]를 누를 수 있는지. 실측을 다녀왔고, 이 사람이 눌러도 거절되지 않을 때만이다."""
    if now_step(one) != "measure" or not is_measuring(one):
        return False
    days = got.days[one.id].measurement
    if not one.self_measured and not (days and days[-1] <= got.today.isoformat()):
        return False
    order = got.orders[one.id]
    doc = order.structured_data
    if get_stage(doc) != _MEASURE:  # 단계가 한글로 적힌 옛 주문은 승인 주소가 받지 않는다.
        return False
    quest, _ = find_stage_quest_for_approve(doc, STAGE_LABELS[_MEASURE], _MEASURE)
    return quest_approve_allowed(got.user, order, _MEASURE, quest)
