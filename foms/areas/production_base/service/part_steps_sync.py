"""part_steps_sync.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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

#: 도면 쓰기 셋의 ``trigger``(표시 API 길은 trigger 없음).
TRIGGER_TRANSFER = "drawing_transfer"
TRIGGER_TRANSFER_CANCEL = "drawing_transfer_cancel"
TRIGGER_ITEM_CANCEL = "item_cancel_after_confirm"


def part_steps_after(sd: Any, marks: Iterable[Any], parts: Optional[Iterable[str]] = None,
                     cleared: Iterable[str] = ()) -> dict[str, bool]:
    """카드를 쓴 파트마다 공정 칸이 있어야 할 값.

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 그 주문의 표시 줄들(``part`` · ``drawing_key`` · ``state`` 를 읽는다 — ORM 줄 또는 같은 모양).
        parts: 맞출 파트만(None = 네 파트). 표시 쓰기는 누른 파트만 맞춘다 — 옛 칸은 그 파트의 다음 카드 쓰기 때(§4-2).
        cleared: 이번 쓰기로 완료 줄이 미정이 된 파트(바로 완료한 도면의 [완료 취소] — 11-27). 그 파트 카드가 모두 미정이어도 카드를 쓴
            파트로 보고 칸을 맞춘다(안 맞추면 켜진 칸이 남아 손 체크 칸으로 잠긴다).

    Returns:
        ``{파트 key: done}`` — 카드를 쓴 파트만. 확정 도면이 0장이면 빈 dict(건드리지 않음) — 다만 ``@order`` 줄이 있으면 그 한 장을
        따른다(주문 카드, :func:`~foms.services.production.part_progress.sheet_keys` — 끝내면 켜짐, 완료 · 시작 취소로 미정이면 꺼짐).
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
    """지금 확정 도면 장들 중 마지막으로 끝낸 사람 이름(``done_at`` 가장 늦은 줄). 0장이면 주문 카드 ``@order`` 줄(:func:`sheet_keys` 와 같은 꼴)."""
    keys = [entry["key"] for entry in resolve_final_drawing_files(sd)] or [ORDER_CARD_KEY]
    rows = [marks[k] for k in keys if k in marks and getattr(marks[k], "done_by_name", None)]
    if not rows:
        return None
    return getattr(max(rows, key=_finish_order), "done_by_name", None)


def _finish_order(row: Any) -> tuple[datetime.datetime, bool, int]:
    """'누가 마지막에 끝냈나' 순서 — ``done_at`` → 이번 요청이 막 쓴 줄 → 줄 id.

    시계 눈금이 거칠면(Windows 약 15ms) 두 사람의 ``done_at`` 이 같다. 그때 ``max`` 는 첫 줄을 돌려줘 먼저 끝낸
    사람 이름이 적혔다. 표시 API 는 이번 쓰기를 저장 전 모습(``id`` 없음)으로 넘기므로, id 가 없는 줄은 저장된
    어떤 줄보다 늦다(방금 쓴 것). 저장된 줄끼리는 id(만든 차례)로 가른다.
    """
    row_id = getattr(row, "id", None)
    return (getattr(row, "done_at", None) or datetime.datetime.min, row_id is None, row_id or 0)


def plan_part_step_changes(sd: Any, marks: Iterable[Any], parts: Optional[Iterable[str]] = None,
                           cleared: Iterable[str] = ()) -> list[StepChange]:
    """지금 칸과 다른 것만 — 바꿀 칸이 없으면 빈 목록(부르는 쪽은 쓰지 않는다 · 버전 그대로). ``parts`` · ``cleared`` 는
    :func:`part_steps_after` 와 같다."""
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
    """바뀜을 sd 에 제자리 적용(호출자가 deepcopy 한 dict) — 지금 공정 API 와 같은 칸 바꾸기 함수."""
    for change in changes:
        set_production_step(sd, change.key, change.done, by_name=change.by_name, at_iso=at_iso, via=VIA_PART_MARKS)


def sync_steps_in_drawing_write(db: Any, order: Any, sd: dict[str, Any], *, actor_user_id: Optional[int],
                                trigger: str) -> list[dict[str, Any]]:
    """도면 쓰기 셋이 고치는 같은 deepcopy(``sd``) 안에서 공정 칸만 더 맞춘다.

    생산 · 시공 단계(도면 바로 반영 단계) 주문에서만 표시 줄을 한 번 읽는다(그 밖 단계는 쿼리 0). 칸이 바뀌면
    이벤트 ``PRODUCTION_STEP_CHECKED``(``via: 'part_marks'`` · ``trigger``)를 같은 tx 에 싣는다. 재대입 ·
    ``flag_modified`` · 버전은 도면 쓰기가 이미 하는 것을 그대로 쓴다.

    Args:
        db: 세션(같은 tx).
        order: 잠근 주문(단계 판정).
        sd: 쓸 structured_data 사본(제자리 수정).
        actor_user_id: 누른 사람.
        trigger: :data:`TRIGGER_TRANSFER` 등.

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
