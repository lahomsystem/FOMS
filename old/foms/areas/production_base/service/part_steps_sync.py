"""도면 표시가 바뀔 때 주문의 공정 칸을 그에 맞춰 켜고 끈다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import insert

from foms.areas.production_base.queries.part_steps_sync import (
    VIA_PART_MARKS,
    step_change_body,
    step_event_rows,
)
from foms.areas.production_base.schemas.part_steps_sync import StepChange
from foms.areas.production_base.service.part_constants import (
    ORDER_CARD_KEY,
    PRODUCTION_PART_KEYS,
)
from foms.areas.production_base.service.part_progress import (
    mark_finished,
    marks_by_part,
    parts_in_use,
    sheet_keys,
)
from foms.areas.production_base.service.steps import set_production_step, step_done_map
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_transfer import is_drawing_hotfix_stage
from models import OrderEvent, ProductionPartMark

#: 도면 쓰기 때문에 칸이 바뀌었을 때 이벤트에 적는 까닭. 표시 API 로 바뀐 것에는 적지 않는다.
TRIGGER_TRANSFER = "drawing_transfer"
TRIGGER_TRANSFER_CANCEL = "drawing_transfer_cancel"
TRIGGER_ITEM_CANCEL = "item_cancel_after_confirm"


def part_steps_after(sd: Any, marks: Iterable[Any], parts: Optional[Iterable[str]] = None,
                     cleared: Iterable[str] = ()) -> dict[str, bool]:
    """카드를 쓴 공정마다 공정 칸이 가져야 할 값을 준다.

    ``parts`` 를 주면 그 공정만 본다. ``cleared`` 는 이번 쓰기로 완료 줄이 미정이 된 공정이다. 카드가 모두 미정이어도 카드를 쓴 공정으로
    보고 칸을 맞춘다. 안 맞추면 켜진 칸이 남아 손으로 체크한 칸으로 잠긴다.

    Returns:
        ``{공정 key: done}``. 확정 도면이 없으면 빈 dict 이고, '도면 없음' 카드(``@order``)가 있으면 그것을 따른다.
    """
    marks = list(marks)
    keys = sheet_keys(sd, marks)
    if not keys:
        return {}
    used = parts_in_use(sd, marks) | set(cleared)
    wanted = set(PRODUCTION_PART_KEYS if parts is None else parts)
    by_part = marks_by_part(marks)
    return {
        part: all(mark_finished(part, getattr(by_part.get(part, {}).get(key), "state", None)) for key in keys)
        for part in PRODUCTION_PART_KEYS if part in used and part in wanted
    }


def _last_finisher(sd: Any, marks: dict[str, Any]) -> Optional[str]:
    """지금 확정 도면을 마지막으로 끝낸 사람 이름. 도면이 없으면 ``@order`` 줄을 본다."""
    keys = [entry["key"] for entry in resolve_final_drawing_files(sd)] or [ORDER_CARD_KEY]
    rows = [marks[k] for k in keys if k in marks and getattr(marks[k], "done_by_name", None)]
    if not rows:
        return None
    return getattr(max(rows, key=_finish_order), "done_by_name", None)


def _finish_order(row: Any) -> tuple[datetime.datetime, bool, int]:
    """누가 마지막에 끝냈는지 가르는 순서. ``done_at`` → 이번 요청이 방금 쓴 줄 → 줄 id.

    시계 눈금이 거칠면(Windows 약 15ms) 두 사람의 ``done_at`` 이 같아져 먼저 끝낸 사람이 적힌다. 방금 쓴 줄은 아직 ``id`` 가 없으므로
    저장된 줄보다 늦은 것으로 본다.
    """
    row_id = getattr(row, "id", None)
    return (getattr(row, "done_at", None) or datetime.datetime.min, row_id is None, row_id or 0)


def plan_part_step_changes(sd: Any, marks: Iterable[Any], parts: Optional[Iterable[str]] = None,
                           cleared: Iterable[str] = ()) -> list[StepChange]:
    """지금 칸과 달라 바꿔야 할 것만 준다. 비면 부르는 쪽은 쓰지 않는다."""
    marks = list(marks)
    wanted = part_steps_after(sd, marks, parts, cleared)
    if not wanted:
        return []
    current = step_done_map(sd)
    by_part = marks_by_part(marks)
    return [
        StepChange(part, done, _last_finisher(sd, by_part[part]) if done else None)
        for part, done in wanted.items() if current.get(part, False) != done
    ]


def apply_part_step_changes(sd: dict[str, Any], changes: Iterable[StepChange], *, at_iso: str) -> None:
    """바뀐 칸을 ``sd`` 에 바로 적는다. ``sd`` 는 부르는 쪽이 deepcopy 한 것이어야 한다."""
    for change in changes:
        set_production_step(sd, change.key, change.done, by_name=change.by_name, at_iso=at_iso, via=VIA_PART_MARKS)


def sync_steps_in_drawing_write(db: Any, order: Any, sd: dict[str, Any], *, actor_user_id: Optional[int],
                                trigger: str) -> list[dict[str, Any]]:
    """도면 쓰기가 고치고 있는 ``sd`` 사본 안에서 공정 칸도 함께 맞춘다.

    도면이 바로 반영되는 생산 · 시공 단계에서만 표시 줄을 읽는다. 칸이 바뀌면 이벤트 ``PRODUCTION_STEP_CHECKED`` 를 같은 트랜잭션에
    적는다. 재대입 · ``flag_modified`` · 버전은 도면 쓰기가 하므로 여기서 하지 않는다.

    Returns:
        바뀐 칸 ``[{order_id, key, done}]``.
    """
    if not is_drawing_hotfix_stage(order):
        return []
    marks = db.query(ProductionPartMark).filter(ProductionPartMark.order_id == order.id).all()
    changes = plan_part_step_changes(sd, marks)
    if not changes:
        return []
    apply_part_step_changes(sd, changes, at_iso=datetime.datetime.now(datetime.timezone.utc).isoformat())
    db.execute(insert(OrderEvent), step_event_rows(order.id, changes, actor_user_id=actor_user_id, trigger=trigger))
    return [step_change_body(order.id, change) for change in changes]
