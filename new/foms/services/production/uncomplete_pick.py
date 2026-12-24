"""완료 취소 고르기 — 완료를 취소할 도면만 다시 연다(사장님 2026-12-10 "제품이 여러 개면 골라서 취소").

``POST /api/orders/<id>/production/uncomplete`` 의 몸에 ``keys``(지금 확정 도면 key 목록)가 있으면 여기를 쓴다. 없으면 지금 길 그대로
(주문을 통째로 제작 중으로 — 도면 1장 주문 · 고르기 창이 없는 화면 · 공장 완료 취소 단추).

고른 것 검사는 [수정 제작]과 한 곳(:func:`foms.services.production.rework_sheets.read_pick` — 지금 도면이 아님 409 · 반장이 남의 공장
도면 403). 쓰기는 [수정 제작]과 달리 **검수만** 되돌린다(사장님 2026-12-10 답 "검수만 되돌리기"):

* 표시를 한 줄도 안 쓴 파트(손으로 켠 옛 칸 · 칸도 도면도 안 쓰고 완료된 주문)는 도면마다 '완료'로 풀어 적는다 — 검수만 고른 도면을
  빼고. 안 풀면 검수 한 장만 미정이 되는 순간 "도면으로 보는 파트"가 되어 안 고른 도면까지 미정으로 읽힌다(``part_progress``).
* 고른 도면의 검수 표시가 끝나 있으면 '미정'으로(이벤트 ``action: 'uncomplete'`` — 기록 글은 ``part_history``). 재단 · 엣지 · 조립은 그대로.
* 공정 칸은 지금 동기화 규칙으로(검수 칸이 꺼진다), 공장 완료 표지는 고른 도면이 있는 공장만 지운다.
"""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import insert, update

from foms.services.datetime_kst import now_utc_naive
from foms.services.production import mark_crew as mc
from foms.services.production.factory_marks import clear_factory_marks
from foms.services.production.part_constants import MARK_STATE_NONE, PART_INSPECT, PRODUCTION_PART_KEYS
from foms.services.production.part_mark_notes import actor_name
from foms.services.production.part_mark_write import MarkWrite, after_views, plan_write
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import cards_used, marks_by_part
from foms.services.production.part_steps_sync import apply_part_step_changes, plan_part_step_changes, step_event_rows
from foms.services.production.rework_sheets import ReworkPick, ReworkRefusal, read_pick
from foms.services.production.step_expand import expand_hand_step
from models import OrderEvent, ProductionPartMark

#: 표시 이벤트 ``action`` · 공정 칸 이벤트 ``trigger``(기록용 낱말 — 도면 쓰기 API 가 받는 누름이 아니다).
ACTION_UNCOMPLETE = "uncomplete"
TRIGGER_UNCOMPLETE = "uncomplete"
#: 되돌리는 파트(사장님 2026-12-10 답).
UNDO_PARTS: tuple[str, ...] = (PART_INSPECT,)


def wants_pick(body: Any) -> bool:
    """몸에 고른 도면(``keys`` — 빈 목록이 아닌 것)이 있는지. 없으면 지금 길(주문 통째로)."""
    return isinstance(body, dict) and isinstance(body.get("keys"), list) and bool(body.get("keys"))


def read_uncomplete_pick(user: Any, sd: Any, body: Any) -> ReworkPick:
    """고른 도면을 검사한다(:func:`read_pick` 한 곳). 도면이 0장인 주문은 고를 것이 없어 409.

    Raises:
        ReworkRefusal: 지금 도면이 아님(409) · 남의 공장 도면(403) · 도면 없는 주문(409).
    """
    pick = read_pick(user, sd, {"keys": body.get("keys")})
    if not pick.entries:
        raise ReworkRefusal(409, "DRAWING_NOT_CURRENT", "도면이 없는 주문이에요. 화면을 다시 열어 주세요.")
    return pick


def apply_uncomplete_pick(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any) -> None:
    """고른 도면의 검수만 미정으로 — 표시 줄 · 이벤트는 여기서, 공정 칸 · 공장 표지는 ``sd`` 에 제자리(부르는 쪽이 재대입)."""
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
    """표시를 한 줄도 안 쓴 파트를 도면마다 '완료'로 풀어 적는다 — 되돌리는 파트(검수)는 고른 도면을 뺀다."""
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


__all__ = ["ACTION_UNCOMPLETE", "TRIGGER_UNCOMPLETE", "UNDO_PARTS", "apply_uncomplete_pick", "read_uncomplete_pick",
           "wants_pick"]
