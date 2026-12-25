"""수정 제작에서 다시 만들 도면이나 다시 할 공정을 검사하고, 카드 표시와 공정 칸에 적는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

from sqlalchemy import insert, update

from foms.areas.production_base.queries.part_steps_sync import step_event_rows
from foms.areas.production_base.schemas.part_steps_sync import STEP_EVENT
from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_constants import DEFAULT_FACTORY
from foms.areas.production_base.service.factory_marks import clear_factory_marks
from foms.areas.production_base.service.factory_scope import (
    OTHER_FACTORY,
    other_factory_message,
)
from foms.areas.production_base.service.order_card import order_entry
from foms.areas.production_base.service.part_access import can_write_sheet
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NONE,
    ORDER_CARD_KEY,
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
from foms.areas.production_base.service.step_expand import (
    UNKNOWN_FINISHER,
    expand_hand_step,
)
from foms.areas.production_base.service.steps import (
    PRODUCTION_STEP_KEYS,
    PRODUCTION_STEP_LABELS,
    PRODUCTION_WORK_STEP_DEFS,
    REWORK_KEYS,
    REWORK_STEPS,
    set_production_step,
    step_done_map,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_factory import sheet_factory
from models import OrderEvent, ProductionPartMark

REWORK_PICK_REQUIRED = "REWORK_PICK_REQUIRED"
PICK_DRAWINGS_MESSAGE = "다시 만들 도면을 골라 주세요. 화면을 새로 고친 뒤 [수정 제작]을 다시 눌러 주세요."
PICK_STEPS_MESSAGE = "다시 할 공정을 골라 주세요. 화면을 새로 고친 뒤 [수정 제작]을 다시 눌러 주세요."
BAD_STEP_MESSAGE = "공정 값이 올바르지 않아요."
DRAWING_NOT_CURRENT = "DRAWING_NOT_CURRENT"

#: 작업 시트에서 보이는 글. 작업 시트에는 [다시 받기] 단추가 없어 도면 화면의 글과 다르다.
NOT_CURRENT_MESSAGE = "도면이 바뀌었어요. 화면을 다시 열어 주세요."
STARTED_MESSAGE = "수정 제작을 시작했어요."

#: 수정 제작이 남기는 값 — 표시 이벤트의 ``action``, 공정 칸의 ``via``, 공정 이벤트의 ``trigger``.
ACTION_REWORK = "rework"
VIA_REWORK = "rework"
TRIGGER_REWORK = "rework"


class ReworkRefusal(Exception):
    """고른 것이 맞지 않아 수정 제작을 거절한다. 화면은 답의 ``message`` 를 그대로 보여 준다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    def body(self) -> dict[str, Any]:
        return {"success": False, "code": self.code, "message": self.message}


@dataclass(frozen=True)
class ReworkPick:
    """검사를 마친 선택. 도면(``entries``, 도면 번호 순)이나 공정(``steps``, 공정 순서) 가운데 하나만 들어 있다."""

    entries: tuple[dict[str, Any], ...] = ()
    numbers: tuple[int, ...] = ()
    factories: tuple[int, ...] = ()
    steps: tuple[str, ...] = ()

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(entry["key"] for entry in self.entries)

    def record(self) -> dict[str, list[str]]:
        """회차 기록(``production.rework``)과 감사에 더하는 값. ``{keys: […]}`` 또는 ``{steps: […]}``."""
        return {REWORK_KEYS: list(self.keys)} if self.entries else {REWORK_STEPS: list(self.steps)}

    def event_extra(self) -> dict[str, Any]:
        """이벤트 ``PRODUCTION_REWORK_STARTED`` 에 더하는 값. 도면을 골랐으면 도면 번호(``numbers``)도 넣는다."""
        return {**self.record(), "numbers": list(self.numbers)} if self.entries else self.record()

    def alarm(self) -> dict[str, Any]:
        """현장 알람(``floor_alarm.note``)에 넘기는 값. ``drawing_keys`` 나 ``steps`` 에 ``factories`` 를 더한다."""
        if self.entries:
            return {"drawing_keys": list(self.keys), "factories": list(self.factories)}
        return {"steps": list(self.steps), "factories": list(self.factories)}

    def message(self) -> str:
        """시작한 뒤 보여 주는 글. "수정 제작을 시작했어요. 도면 2장을 다시 만들어요." 또는 "… 조립 · 검수를 다시 해요."."""
        if self.entries:
            return f"{STARTED_MESSAGE} 도면 {len(self.entries)}장을 다시 만들어요."
        return f"{STARTED_MESSAGE} {_object_words([PRODUCTION_STEP_LABELS[key] for key in self.steps])} 다시 해요."


def _object_words(labels: list[str]) -> str:
    """공정 이름을 잇고 마지막 글자의 받침에 맞춰 을/를을 붙인다. 예: "조립 · 검수를"."""
    text = " · ".join(labels)
    last = text[-1]
    final = (ord(last) - ord("가")) % 28 if "가" <= last <= "힣" else 1
    return f"{text}{'을' if final else '를'}"


def read_pick(user: Any, sd: Any, body: Any) -> ReworkPick:
    """요청에서 고른 것을 검사한다. 확정 도면이 있는 주문은 ``keys`` 만, 없는 주문은 ``steps`` 만 읽는다.

    Args:
        user: 누른 사람. 반장이나 관리자인지는 부르는 쪽이 이미 확인했고, 여기서는 그 공장 도면을 고를 수 있는지 본다.
        sd: 잠근 주문의 ``structured_data``. 읽기만 한다.
        body: 요청 본문.

    Raises:
        ReworkRefusal: 고르지 않았거나 모르는 공정(400), 지금 확정 도면이 아님(409), 다른 공장 도면(403).
    """
    body = body if isinstance(body, dict) else {}
    files = resolve_final_drawing_files(sd if isinstance(sd, dict) else {})
    if not files:
        return _read_steps(body.get(REWORK_STEPS))
    raw = body.get(REWORK_KEYS)
    if not isinstance(raw, list) or not raw:
        raise ReworkRefusal(400, REWORK_PICK_REQUIRED, PICK_DRAWINGS_MESSAGE)
    current = {entry["key"] for entry in files}
    if any(not isinstance(key, str) or key not in current for key in raw):
        raise ReworkRefusal(409, DRAWING_NOT_CURRENT, NOT_CURRENT_MESSAGE)
    picked, seen = [], set()
    for number, entry in enumerate(files, 1):
        if entry["key"] not in raw or entry["key"] in seen:  # 확정 도면에 같은 key 가 두 번 있어도 표시 줄은 하나다
            continue
        seen.add(entry["key"])
        factory = sheet_factory(sd, entry)
        if not can_write_sheet(user, factory):
            raise ReworkRefusal(403, OTHER_FACTORY, other_factory_message(factory))
        picked.append((number, entry, factory))
    return ReworkPick(entries=tuple(entry for _n, entry, _f in picked), numbers=tuple(n for n, _e, _f in picked),
                      factories=tuple(sorted({f for _n, _e, f in picked})))


def _read_steps(raw: Any) -> ReworkPick:
    if not isinstance(raw, list) or not raw:
        raise ReworkRefusal(400, REWORK_PICK_REQUIRED, PICK_STEPS_MESSAGE)
    if any(not isinstance(key, str) or key not in PRODUCTION_STEP_KEYS for key in raw):
        raise ReworkRefusal(400, "BAD_REQUEST", BAD_STEP_MESSAGE)
    steps = tuple(key for key, _label in PRODUCTION_WORK_STEP_DEFS if key in raw)
    if not steps:  # 엣지는 보기만 하는 공정이라, 엣지만 고르면 안 고른 것과 같다
        raise ReworkRefusal(400, REWORK_PICK_REQUIRED, PICK_STEPS_MESSAGE)
    return ReworkPick(steps=steps, factories=(DEFAULT_FACTORY,))


def apply_pick(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any, *, count: int) -> None:
    """고른 것을 적는다. 표시 줄과 이벤트는 DB 에 쓰고, 공정 칸과 공장 완료 표시는 ``sd`` 를 바로 고친다.

    ``sd`` 를 주문에 다시 넣는 일은 부르는 쪽이 한다.

    Args:
        db: 주문을 잠근 트랜잭션의 세션.
        order: 잠근 주문.
        sd: 부르는 쪽이 만든 사본. ``production`` 이 사전이어야 한다.
        pick: :func:`read_pick` 의 결과.
        user: 누른 사람.
        count: 이번이 몇 번째 수정 제작인지. 표시 이벤트의 ``rework_count`` 에 적는다.
    """
    if pick.entries:
        _apply_drawings(db, order, sd, pick, user, count)
    else:
        _apply_steps(db, order, sd, pick, user, count)


def _apply_drawings(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any, count: int) -> None:
    now = now_utc_naive()
    rows = order_marks(db, order.id)  # 네 공정의 줄을 한 번에 읽는다
    writes = _settle_rest(db, order, sd, rows, set(pick.keys), user, now)
    by_part = marks_by_part(rows)
    undone: list[MarkWrite] = []
    for entry in pick.entries:
        for part in PRODUCTION_PART_KEYS:
            row = by_part.get(part, {}).get(entry["key"])
            if row is None or str(row.state or MARK_STATE_NONE) == MARK_STATE_NONE:
                continue  # 줄이 없거나 이미 미정이면 쓸 것이 없다
            write = plan_write(order, entry, row, part=part, target=MARK_STATE_NONE, user=user, action=ACTION_REWORK,
                               override=False, now=now)
            write.event["payload"].update(holders_before=_people_before(write.before), rework_count=count)
            undone.append(write)
    views = after_views(rows, writes + undone).get(int(order.id), [])
    # 네 공정 모두 안 끝난 도면이 생겼으므로 켜져 있던 공정 칸이 모두 꺼진다
    changes = plan_part_step_changes(sd, views, None, PRODUCTION_PART_KEYS)
    apply_part_step_changes(sd, changes, at_iso=datetime.datetime.now(datetime.timezone.utc).isoformat())
    events = [w.event for w in undone] + step_event_rows(order.id, changes, actor_user_id=user.id, trigger=TRIGGER_REWORK,
                                                         actor_name=actor_name(user))
    if undone:  # 고른 도면이 몇 장이든 표마다 한 번만 쓴다
        db.execute(update(ProductionPartMark), [{"id": w.row_id, **w.values} for w in undone])
    if events:
        db.execute(insert(OrderEvent), events)
    clear_factory_marks(sd, pick.factories)  # 고른 도면이 없는 공장은 완료로 남긴다


def _settle_rest(db: Any, order: Any, sd: dict[str, Any], rows: list[Any], picked: set[str], user: Any,
                 now: datetime.datetime) -> list[MarkWrite]:
    """카드를 한 번도 안 쓴 공정은 고르지 않은 도면을 모두 완료로 적는다. 카드를 쓴 공정은 건드리지 않는다.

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
        writes += expand_hand_step(db, order, sd, rows, part, exclude_keys=picked, user=user,
                                   done_by_name=str(step.get("by_name") or "").strip() if hand else "",
                                   done_at=(mc.from_iso(step.get("at")) if hand else None) or now)
    return writes


def _people_before(before: Any) -> list[dict[str, Any]]:
    """미정으로 돌리기 전에 작업한 사람들 ``[{uid, name, done}]``. 함께 작업한 목록이 없으면 끝낸 사람 하나만 준다."""
    crew = [{"uid": m.get("uid"), "name": m.get("name"), "done": mc.is_done(m)} for m in before.crew]
    if crew or not before.done_by_name:
        return crew
    return [{"uid": before.done_by_user_id, "name": before.done_by_name, "done": True}]


def _undo_order_cards(db: Any, order: Any, pick: ReworkPick, user: Any, now: datetime.datetime, count: int) -> list[MarkWrite]:
    """고른 공정의 '도면 없음' 카드(``@order``) 줄을 미정으로 돌린다. 이벤트는 돌려주기만 하고 부르는 쪽이 적는다.

    공정 칸만 끄고 완료 줄을 남기면 그 공정이 곧바로 다시 완료로 읽힌다.
    """
    by_part = marks_by_part(order_marks(db, order.id))
    undone: list[MarkWrite] = []
    for part in pick.steps:
        row = by_part.get(part, {}).get(ORDER_CARD_KEY)
        if row is None or str(row.state or MARK_STATE_NONE) == MARK_STATE_NONE:
            continue
        write = plan_write(order, order_entry(), row, part=part, target=MARK_STATE_NONE, user=user, action=ACTION_REWORK,
                           override=False, now=now)
        write.event["payload"].update(holders_before=_people_before(write.before), rework_count=count)
        undone.append(write)
    if undone:
        db.execute(update(ProductionPartMark), [{"id": w.row_id, **w.values} for w in undone])
    return undone


def _apply_steps(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any, count: int = 0) -> None:
    now = now_utc_naive()
    at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    was = step_done_map(sd)
    name = actor_name(user)
    events: list[dict[str, Any]] = [w.event for w in _undo_order_cards(db, order, pick, user, now, count)]
    for key, _label in PRODUCTION_WORK_STEP_DEFS:  # 엣지는 보기만 하는 공정이라 칸을 건드리지 않는다
        done = key not in pick.steps  # 고른 공정은 끄고 나머지는 켠다. 꺼져 있던 칸은 이름 없이 켠다
        if was.get(key, False) == done:
            continue
        set_production_step(sd, key, done, by_name=None, at_iso=at_iso, via=VIA_REWORK)
        payload = {"key": key, "done": done, "domain": "PRODUCTION_DOMAIN", "action": STEP_EVENT, "via": VIA_REWORK,
                   "trigger": TRIGGER_REWORK, **({UNKNOWN_FINISHER: True} if done else {"by_name": name})}
        events.append({"order_id": int(order.id), "event_type": STEP_EVENT, "payload": payload,
                       "created_by_user_id": user.id, "created_at": now})
    if events:
        db.execute(insert(OrderEvent), events)
    clear_factory_marks(sd)  # 도면이 없으면 공장을 가릴 수 없으니 남은 공장 완료 표시를 모두 지운다
