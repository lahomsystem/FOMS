"""도면 없이 만들던 주문에 도면이 처음 오면, '도면 없음' 카드에 적힌 작업을 새 도면 줄로 옮긴다."""

from __future__ import annotations

import copy
import datetime
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from sqlalchemy import insert, update

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_constants import DEFAULT_FACTORY
from foms.areas.production_base.service.order_card import order_entry
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
    MARK_STATE_NONE,
    ORDER_CARD_KEY,
    PRODUCTION_PART_KEYS,
)
from foms.areas.production_base.service.part_mark_notes import event_payload
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    ACTION_DONE,
    ACTION_TAKE,
    MARK_COLUMNS,
    MarkSnapshot,
)
from foms.areas.production_base.service.part_mark_write import (
    PART_MARK_EVENT,
    MarkWrite,
    plan_write,
)
from foms.areas.production_base.service.part_progress import (
    cards_used,
    marks_by_part,
    order_card_parts,
)
from foms.areas.production_base.service.step_expand import expand_hand_step
from foms.areas.production_base.service.steps import step_done_map
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.drawing_transfer import is_drawing_hotfix_stage
from models import OrderEvent, ProductionPartMark

_PRODUCTION = "PRODUCTION"

#: 옮기면서 남긴 기록의 ``via``. ``ACTION_ORDER_CARD`` 는 옛 카드를 미정으로 돌린 기록의 ``action`` 이고, 사람이 누르는 단추는 아니다.
VIA_ORDER_CARD = "order_card"
ACTION_ORDER_CARD = "order_card"

#: 옮길 상태마다 새 도면 줄 기록에 적을 ``action``. 바뀐 기록 창이 '맡음 · 완료 · 기본'으로 읽는다.
_COPY_ACTIONS = {MARK_STATE_NEED: ACTION_TAKE, MARK_STATE_DONE: ACTION_DONE, MARK_STATE_BASIC: ACTION_BASIC}


def first_arrival(order: Any, sd: Any) -> bool:
    """생산이나 시공 단계 주문의 확정 도면이 이번 저장으로 0장에서 1장 이상이 되는지.

    ``order`` 에는 저장하기 전 문서가, ``sd`` 에는 저장할 사본이 들어 있어야 한다. 시공 단계도 보는 까닭은
    '도면 없음' 카드로 제작을 끝낸 주문 때문이다. 옮기지 않으면 공정 칸 맞추기가 비어 있는 새 도면을 보고 켜진 칸을 모두 끈다.
    """
    before = getattr(order, "structured_data", None)
    return (is_drawing_hotfix_stage(order) and not resolve_final_drawing_files(before if isinstance(before, dict) else {})
            and bool(resolve_final_drawing_files(sd if isinstance(sd, dict) else {})))


def leftover_order_card(sd: Any, marks: Iterable[Any]) -> bool:
    """확정 도면이 있는데 '도면 없음' 카드에도 작업이 남아 있는지. 생산 단계 밖에서 도면을 받은 주문이 이렇다."""
    return bool(resolve_final_drawing_files(sd if isinstance(sd, dict) else {})) and bool(order_card_parts(marks))


def _worker_name(row: Any) -> Optional[str]:
    """기록에 적을 이름. 완료와 기본은 끝낸 사람, 작업 중은 맡은 사람이다."""
    if str(row.state) in (MARK_STATE_DONE, MARK_STATE_BASIC):
        return row.done_by_name or None
    return row.picked_by_name or None


def _copy(order: Any, src: Any, entry: dict[str, Any], part: str, user: Any, now: datetime.datetime) -> tuple[dict, dict]:
    """'도면 없음' 카드 줄을 베낀 새 도면 줄과 그 기록. 일한 사람과 시각은 그대로 두고 고친 사람과 고친 때만 새로 적는다."""
    values = {column: getattr(src, column, None) for column in MARK_COLUMNS}
    values.update(order_id=int(order.id), drawing_key=entry["key"], sheet_id=entry.get("sheet_id"), part=part,
                  holders=copy.deepcopy(src.holders), updated_by_user_id=getattr(user, "id", None), updated_at=now)
    state = str(src.state)
    payload = event_payload(entry, MarkSnapshot(), part=part, target=state, user=user, action=_COPY_ACTIONS[state], override=False,
                            crew_after=mc.crew_of(src))
    payload.update(via=VIA_ORDER_CARD, by_name=_worker_name(src))
    event = {"order_id": int(order.id), "event_type": PART_MARK_EVENT, "created_by_user_id": getattr(user, "id", None),
             "created_at": now, "payload": payload}
    return values, event


def _clear(order: Any, src: Any, part: str, keys: list[str], user: Any, now: datetime.datetime) -> MarkWrite:
    """옮기고 난 '도면 없음' 카드 줄을 미정으로 돌린다. 기록에는 어느 도면으로 옮겼는지 남긴다."""
    write = plan_write(order, order_entry(), src, part=part, target=MARK_STATE_NONE, user=user, action=ACTION_ORDER_CARD,
                       override=False, now=now)
    write.event["payload"].update(via=VIA_ORDER_CARD, to_keys=keys)
    return write


def _hand_parts(db: Any, order: Any, sd: dict[str, Any], marks: list[Any], user: Any, now: datetime.datetime,
                before_keys: Iterable[str]) -> list[str]:
    """손으로 켠 공정 칸을 지금 도면마다 완료로 풀어 적고, 그 공정들을 돌려준다. 끝낸 사람과 시각은 칸을 켠 사람과 시각이다.

    칸이 켜졌는데 '도면 없음' 카드에도, 저장하기 전 도면(``before_keys``)에도 작업이 없으면 손으로 켠 것이다.
    더 옛날 도면에 남은 줄은 세지 않는다. 그것까지 세면 옛 도면에서 끝낸 공정이 빠져 칸 맞추기가 켜진 칸을 끈다.
    저장하기 전 도면에 작업이 있던 공정은 손으로 켠 것이 아니라서 칸 맞추기에 맡긴다.
    """
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    steps = {str(s.get("key")): s for s in production.get("steps") or [] if isinstance(s, dict)}
    counted = {ORDER_CARD_KEY, *before_keys}
    used = cards_used(m for m in marks if getattr(m, "drawing_key", None) in counted)
    done_map = step_done_map(sd)
    done: list[str] = []
    for part in (p for p in PRODUCTION_PART_KEYS if done_map.get(p) and p not in used):
        step = steps.get(part) or {}
        expand_hand_step(db, order, sd, marks, part, exclude_keys=(), user=user, done_by_name=str(step.get("by_name") or "").strip(),
                         done_at=mc.from_iso(step.get("at")) or now)
        done.append(part)
    return done


@dataclass
class _Moves:
    """한꺼번에 저장하려고 모아 둔 것. ``parts`` 는 새 도면 줄을 하나라도 넣은 공정이다."""

    inserts: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    clears: list[MarkWrite] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)


def _target_entries(sd: dict[str, Any], src: Any) -> list[dict[str, Any]]:
    """카드 줄을 옮겨 적을 도면. 완료와 기본은 모든 도면에, 작업 중은 1공장 도면에만 옮긴다.

    '도면 없음' 카드는 1공장 카드라서, 작업 중인 것을 2공장 도면에 옮기면 맡은 사람이 끝낼 수 없다.
    """
    entries = resolve_final_drawing_files(sd)
    if str(src.state) != MARK_STATE_NEED:
        return entries
    return [e for e in entries if sheet_factory(sd, e) == DEFAULT_FACTORY]


def _plan_moves(order: Any, sd: dict[str, Any], marks: list[Any], user: Any, now: datetime.datetime) -> _Moves:
    """공정마다 '도면 없음' 카드 줄을 어느 도면에 옮길지 정한다. 이미 줄이 있는 도면은 건드리지 않는다."""
    moves = _Moves()
    by_part = marks_by_part(marks)
    for part in PRODUCTION_PART_KEYS:
        rows = by_part.get(part, {})
        src = rows.get(ORDER_CARD_KEY)
        if src is None or str(src.state or MARK_STATE_NONE) not in _COPY_ACTIONS:
            continue
        keys: list[str] = []
        for entry in _target_entries(sd, src):
            if entry["key"] in rows or entry["key"] in keys:
                continue
            values, event = _copy(order, src, entry, part, user, now)
            moves.inserts.append(values)
            moves.events.append(event)
            keys.append(entry["key"])
        moves.clears.append(_clear(order, src, part, keys, user, now))
        if keys:
            moves.parts.append(part)
    return moves


def _save_moves(db: Any, moves: _Moves) -> None:
    """모아 둔 것을 표마다 문 하나로 저장한다. 도면이나 공정이 많아도 문 수는 늘지 않는다."""
    if moves.inserts:
        db.execute(insert(ProductionPartMark), moves.inserts)
    if moves.clears:
        db.execute(update(ProductionPartMark), [{"id": w.row_id, **w.values} for w in moves.clears])
    events = moves.events + [w.event for w in moves.clears]
    if events:
        db.execute(insert(OrderEvent), events)


def carry_order_card(db: Any, order: Any, sd: dict[str, Any], marks: Iterable[Any], *, user: Any,
                     before_keys: Iterable[str] = ()) -> list[str]:
    """'도면 없음' 카드의 작업과 손으로 켠 공정을 새 도면 줄로 옮기고, 옮긴 공정을 공정 차례로 돌려준다.

    부르는 쪽이 주문을 잠그고 ``first_arrival`` 이나 ``leftover_order_card`` 로 옮길 때인지 먼저 본다.
    ``sd`` 는 확정 도면이 들어 있는 저장할 사본이고 여기서는 읽기만 한다. ``marks`` 는 잠근 뒤 읽은 표시 줄,
    ``before_keys`` 는 저장하기 전 확정 도면이다.
    """
    marks = list(marks)
    now = now_utc_naive()
    moves = _plan_moves(order, sd, marks, user, now)
    _save_moves(db, moves)
    hand = _hand_parts(db, order, sd, marks, user, now, before_keys)
    if moves.clears or hand:
        # 위에서 쓴 문은 세션이 들고 있는 줄을 고치지 않는다. 그대로 두면 뒤따르는 공정 칸 맞추기가 옛 '미정'을 읽고
        # 켜진 칸을 끈다. 줄을 만료시켜 새 값을 읽게 한다.
        for row in marks:
            db.expire(row)
    return [part for part in PRODUCTION_PART_KEYS if part in moves.parts or part in hand]
