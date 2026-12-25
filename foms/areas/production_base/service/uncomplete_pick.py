"""제작 완료를 취소할 때 고른 도면의 검수만 미정으로 돌리고, 나머지 완료는 그대로 남긴다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import insert, update

from foms.areas.production_base.queries.part_steps_sync import step_event_rows
from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_marks import clear_factory_marks
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NONE,
    PART_INSPECT,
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
from foms.areas.production_base.service.rework_sheets import (
    ReworkPick,
    ReworkRefusal,
    read_pick,
)
from foms.areas.production_base.service.step_expand import expand_hand_step
from foms.services.datetime_kst import now_utc_naive
from models import OrderEvent, ProductionPartMark

#: 표시 이벤트의 ``action`` 값과 공정 칸 이벤트의 ``trigger`` 값. 기록에만 쓰고, 도면 쓰기 API 는 이 값을 받지 않는다.
ACTION_UNCOMPLETE = "uncomplete"
TRIGGER_UNCOMPLETE = "uncomplete"

#: 미정으로 돌리는 공정.
UNDO_PARTS: tuple[str, ...] = (PART_INSPECT,)


def wants_pick(body: Any) -> bool:
    """요청 본문에 고른 도면(``keys``)이 있는지. 없거나 빈 목록이면 주문 전체의 완료를 취소한다."""
    return isinstance(body, dict) and isinstance(body.get("keys"), list) and bool(body.get("keys"))


def read_uncomplete_pick(user: Any, sd: Any, body: Any) -> ReworkPick:
    """고른 도면을 :func:`read_pick` 으로 검사한다.

    Raises:
        ReworkRefusal: 확정 도면이 없는 주문(400), 지금 확정 도면이 아님(409), 다른 공장 도면(403).
    """
    pick = read_pick(user, sd, {"keys": body.get("keys")})
    if not pick.entries:
        raise ReworkRefusal(409, "DRAWING_NOT_CURRENT", "도면이 없는 주문이에요. 화면을 다시 열어 주세요.")
    return pick


def apply_uncomplete_pick(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any) -> None:
    """고른 도면의 검수를 미정으로 돌린다. 표시 줄과 이벤트는 DB 에 쓰고, 공정 칸과 공장 완료 표시는 ``sd`` 를 바로 고친다.

    ``sd`` 를 주문에 다시 넣는 일은 부르는 쪽이 한다.
    """
    now = now_utc_naive()
    rows = order_marks(db, order.id)
    picked = set(pick.keys)
    writes = _settle_unmarked(db, order, sd, rows, picked, user, now)
    by_part = marks_by_part(rows)
    undone: list[MarkWrite] = []
    for entry in pick.entries:
        for part in UNDO_PARTS:
            row = by_part.get(part, {}).get(entry["key"])
            if row is None or str(row.state or MARK_STATE_NONE) == MARK_STATE_NONE:
                continue
            undone.append(plan_write(order, entry, row, part=part, target=MARK_STATE_NONE, user=user,
                                     action=ACTION_UNCOMPLETE, override=False, now=now))
    views = after_views(rows, writes + undone).get(int(order.id), [])
    changes = plan_part_step_changes(sd, views, None, PRODUCTION_PART_KEYS)
    apply_part_step_changes(sd, changes, at_iso=datetime.datetime.now(datetime.timezone.utc).isoformat())
    events = [w.event for w in undone] + step_event_rows(order.id, changes, actor_user_id=user.id,
                                                         trigger=TRIGGER_UNCOMPLETE, actor_name=actor_name(user))
    if undone:
        db.execute(update(ProductionPartMark), [{"id": w.row_id, **w.values} for w in undone])
    if events:
        db.execute(insert(OrderEvent), events)
    clear_factory_marks(sd, pick.factories)


def _settle_unmarked(db: Any, order: Any, sd: dict[str, Any], rows: list[Any], picked: set[str], user: Any,
                     now: datetime.datetime) -> list[MarkWrite]:
    """카드를 한 번도 안 쓴 공정은 도면마다 완료로 적는다. 검수는 고른 도면을 빼고 적는다.

    공정 칸을 손으로 켰으면 그 사람 이름과 시각을, 칸도 켜지 않았으면 이름 없이 지금 시각을 적는다.
    """
    used = cards_used(rows)
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    steps = {str(s.get("key")): s for s in production.get("steps") or [] if isinstance(s, dict)}
    writes: list[MarkWrite] = []
    for part in PRODUCTION_PART_KEYS:
        if part in used:
            continue
        step = steps.get(part) or {}
        hand = bool(step.get("done"))
        writes += expand_hand_step(db, order, sd, rows, part, exclude_keys=picked if part in UNDO_PARTS else (),
                                   user=user, done_by_name=str(step.get("by_name") or "").strip() if hand else "",
                                   done_at=(mc.from_iso(step.get("at")) if hand else None) or now)
    return writes
