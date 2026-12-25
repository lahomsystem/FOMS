"""고른 도면의 표시를 미정으로 돌리고 공정 칸 · 이벤트 · 공장 완료 표시를 함께 맞춘다. 수정 제작과 완료 취소가 같이 쓴다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy import insert, update

from foms.areas.production_base.queries.part_steps_sync import step_event_rows
from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_marks import clear_factory_marks
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NONE,
    PRODUCTION_PART_KEYS,
)
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_mark_write import (
    MarkWrite,
    after_views,
    plan_write,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import cards_used, marks_by_part
from foms.areas.production_base.service.part_steps_sync import (
    apply_part_step_changes,
    plan_part_step_changes,
)
from foms.areas.production_base.service.step_expand import expand_hand_step
from foms.services.datetime_kst import now_utc_naive
from models import OrderEvent, ProductionPartMark


@dataclass(frozen=True)
class Undo:
    """무엇을 미정으로 돌릴지. ``action`` 과 ``trigger`` 는 기록에 남는 이름이고, ``note`` 는 표시 이벤트마다 더 적을 것을 채운다."""

    entries: tuple[Any, ...]
    factories: tuple[int, ...]
    parts: tuple[str, ...]
    action: str
    trigger: str
    note: Optional[Callable[[MarkWrite], None]] = None


def undo_drawings(db: Any, order: Any, sd: dict[str, Any], undo: Undo, user: Any) -> None:
    """고른 도면의 고른 공정을 미정으로 돌린다. 표시 줄과 이벤트는 DB 에 쓰고, 공정 칸과 공장 완료 표시는 ``sd`` 를 바로 고친다.

    ``sd`` 를 주문에 다시 넣는 일은 부르는 쪽이 한다. 고른 도면이 없는 공장은 완료로 남긴다.
    """
    now = now_utc_naive()
    rows = order_marks(db, order.id)  # 네 공정의 줄을 한 번에 읽는다
    settled = _settle_unmarked(db, order, sd, rows, undo, user, now)
    undone = _undone_writes(order, rows, undo, user, now)
    views = after_views(rows, settled + undone).get(int(order.id), [])
    changes = plan_part_step_changes(sd, views, None, PRODUCTION_PART_KEYS)
    apply_part_step_changes(sd, changes, at_iso=datetime.datetime.now(datetime.timezone.utc).isoformat())
    events = [w.event for w in undone] + step_event_rows(order.id, changes, actor_user_id=user.id, trigger=undo.trigger,
                                                         actor_name=actor_name(user))
    if undone:  # 고른 도면이 몇 장이든 표마다 한 번만 쓴다
        db.execute(update(ProductionPartMark), [{"id": w.row_id, **w.values} for w in undone])
    if events:
        db.execute(insert(OrderEvent), events)
    clear_factory_marks(sd, undo.factories)


def _undone_writes(order: Any, rows: list[Any], undo: Undo, user: Any, now: datetime.datetime) -> list[MarkWrite]:
    """미정으로 돌릴 줄. 줄이 없거나 이미 미정이면 쓸 것이 없다."""
    by_part = marks_by_part(rows)
    undone: list[MarkWrite] = []
    for entry in undo.entries:
        for part in undo.parts:
            row = by_part.get(part, {}).get(entry["key"])
            if row is None or str(row.state or MARK_STATE_NONE) == MARK_STATE_NONE:
                continue
            write = plan_write(order, entry, row, part=part, target=MARK_STATE_NONE, user=user, action=undo.action,
                               override=False, now=now)
            if undo.note is not None:
                undo.note(write)
            undone.append(write)
    return undone


def _settle_unmarked(db: Any, order: Any, sd: dict[str, Any], rows: list[Any], undo: Undo, user: Any,
                     now: datetime.datetime) -> list[MarkWrite]:
    """카드를 한 번도 안 쓴 공정은 도면마다 완료로 적는다. 미정으로 돌릴 공정에서는 고른 도면을 빼고 적는다.

    공정 칸을 손으로 켰으면 그 사람 이름과 시각을, 칸도 켜지 않았으면 이름 없이 지금 시각을 적는다.
    """
    used = cards_used(rows)
    picked = {entry["key"] for entry in undo.entries}
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    steps = {str(s.get("key")): s for s in production.get("steps") or [] if isinstance(s, dict)}
    writes: list[MarkWrite] = []
    for part in PRODUCTION_PART_KEYS:
        if part in used:
            continue
        step = steps.get(part) or {}
        hand = bool(step.get("done"))
        writes += expand_hand_step(db, order, sd, rows, part, exclude_keys=picked if part in undo.parts else (),
                                   user=user, done_by_name=str(step.get("by_name") or "").strip() if hand else "",
                                   done_at=(mc.from_iso(step.get("at")) if hand else None) or now)
    return writes
