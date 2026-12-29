"""생산에서 일어난 일마다 누구에게 어떤 알람을 보내고, 어떤 알람을 닫을지 정한다."""

from __future__ import annotations

import datetime
from functools import partial
from typing import Any, Callable, Iterable, Optional

from foms.areas.production_base.queries import floor_alarm_text
from foms.areas.production_base.queries.floor_alarm_reads import Plan, is_open
from foms.areas.production_base.queries.floor_alarm_rules import ONCE_TYPES
from foms.areas.production_base.schemas.floor_alarm_reads import (
    RECENT_HOURS,
    SENT_HOURS,
)
from foms.areas.production_base.schemas.floor_alarm_rules import STAGE_PRODUCTION, Text
from foms.areas.production_base.service import floor_alarm_text as T
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    account_production_factory,
)
from foms.areas.production_base.service.floor_alarm_reads import (
    Reads,
    actor_factory,
    can_receive,
    make_alarm,
    people,
)
from foms.areas.production_base.service.order_card import alarm_numbers
from foms.areas.production_base.service.separate_rows import unmade_outsource
from foms.areas.production_base.service.ship_dates import (
    due_day,
    kind_word,
    order_ship_dates,
)
from foms.areas.production_base.service.steps import (
    PRODUCTION_WORK_STEP_KEYS,
    step_done_map,
)
from foms.services.orders.drawing_factory import present_factories
from foms.services.orders.drawing_fix import blocked, blocked_entries
from foms.services.orders.drawing_fix_requests import find_request
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.state_axes import read_main_stage

#: 시공일이 바뀌었을 때, 바뀐 뒤 출고일이 오늘부터 이 날 수 안이어야 알린다.
DATE_NEAR_DAYS = 2


class _Case:
    """사건 하나를 푸는 자리 — 주문과 재료를 들고 알람을 더하거나 닫는다."""

    def __init__(self, reads: Reads, note: dict[str, Any], order: Any) -> None:
        self.reads, self.note, self.order = reads, note, order
        # (받는 사람, 종류, 글 짓기, 번호, 다시 짓기, 관리자도 받는지, 폰 알림 빼기). 받을 수 있는지와 언어는 finish 가 한 번에 본다
        self._wanted: list[tuple[Any, str, Callable[..., tuple[str, str]], tuple[int, ...], Any, bool, bool]] = []
        self.sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        self.m: dict[str, Any] = note.get("m") or {}
        self.actor_id, self.actor_name = note.get("by"), str(note.get("by_name") or "")
        self.plan = Plan()
        # 지금 도면 {key: 번호}. 도면 없는 주문은 주문 카드 {'@order': None} 하나라 그 카드의 작업자도 알람을 받는다
        self.numbers = alarm_numbers(self.sd)
        customer = ((self.sd.get("parties") or {}).get("customer") or {}).get("name") or getattr(order, "customer_name", "")
        ship = order_ship_dates(order)
        due = due_day((day for day, _kind in ship), reads.today)
        self._customer = str(customer or "").strip()
        self._when = f"{due.month}/{due.day} {kind_word(ship[0][1])}" if due is not None else ""

    def scene(self, numbers: Iterable[Any] = (), part: str = "") -> T.Scene:
        found = tuple(sorted({int(n) for n in numbers if isinstance(n, int)}))
        return T.Scene(customer=self._customer, when=self._when, numbers=found, actor=self.actor_name, part=part)

    @property
    def marks(self) -> list[Any]:
        return self.reads.marks(int(self.order.id))

    def _actor(self) -> Any:
        return self.reads.users([self.actor_id]).get(self.actor_id) if isinstance(self.actor_id, int) else None

    @property
    def by_drawing_team(self) -> bool:
        """누른 사람이 도면팀인지. 적을 때 팀을 남겼으면 그 값을 쓰고, 이름만 남겼으면 사람을 읽는다."""
        team = self.note["by_team"] if "by_team" in self.note else getattr(self._actor(), "team", None)
        return normalize_team(team) == "DRAWING"

    def material_keys(self) -> dict[str, Any]:
        """재료의 도면을 ``{key: 번호}`` 로. 지금 도면에 없는 key 는 번호가 None."""
        keys = [str(k) for k in self.m.get("drawing_keys") or [] if k]
        if not keys and isinstance(self.m.get("numbers"), (list, tuple)):
            by_no = {no: key for key, no in self.numbers.items()}
            keys = [by_no[n] for n in self.m["numbers"] if n in by_no]
        return {key: self.numbers.get(key) for key in keys}

    def add(self, uid: Any, ntype: str, text: Callable[..., tuple[str, str]], *, numbers: Iterable[int] = (),
            render: Optional[Callable[..., tuple[str, str]]] = None, quiet: bool = False) -> None:
        """알람 후보를 더한다. 누른 본인과 같은 종류가 겹치는 사람은 뺀다.

        ``text(lang=…)`` 는 (제목, 본문)을 짓는 함수다. ``quiet`` 는 공장 전체로 넓혀서 받는 사람이라 폰 알림을 걸지 않는다는 뜻이다.
        """
        again = any(w[0] == uid and w[1] == ntype for w in self._wanted)
        if isinstance(uid, int) and not isinstance(uid, bool) and uid != self.actor_id and not again:
            self._wanted.append((uid, ntype, text, tuple(sorted(set(numbers))), render, quiet))

    def has(self, uid: Any) -> bool:
        """이 사건에서 이미 알람을 받기로 한 사람인지. 한 가지 일로 한 사람에게 알람을 하나만 보낸다."""
        return any(w[0] == uid for w in self._wanted)

    def finish(self) -> Plan:
        """후보들을 한 번에 읽어, 받을 수 있는 사람의 알람만 그 사람 언어로 남긴다."""
        users = self.reads.users(w[0] for w in self._wanted)
        for uid, ntype, text, numbers, render, quiet in self._wanted:
            if not can_receive(users.get(uid)):
                continue
            if ntype in ONCE_TYPES:  # 같은 flush 의 앞 사건이 이미 보낸 멈춤이면 뺀다
                seen = (int(self.order.id), int(uid), ntype)
                if seen in self.reads.told:
                    continue
                self.reads.told.add(seen)
            self.plan.alarms.append(make_alarm(users.get(uid), uid, ntype, text, numbers, render, quiet))
        return self.plan

    def sent(self, ntype: str, *, open_only: bool = False, hours: int = SENT_HOURS) -> dict[int, list[tuple[Any, Any]]]:
        """이 주문으로 그 종류 알람을 받았던 사람 → 줄들. ``open_only`` 면 아직 확인을 안 누른 것만 본다."""
        since = self.reads.now - datetime.timedelta(hours=RECENT_HOURS if open_only else hours)
        out: dict[int, list[tuple[Any, Any]]] = {}
        for notif, state in self.reads.recent(int(self.order.id)):
            if notif.notification_type == ntype and notif.created_at >= since and (not open_only or is_open(state)):
                out.setdefault(int(state.user_id), []).append((notif, state))
        return out

    def close(self, rows: Iterable[tuple[Any, Any]]) -> None:
        self.plan.close.extend(row for row in rows if row not in self.plan.close)

    def blocked_keys(self) -> dict[str, Any]:
        """쓰기 뒤에 막혀 있는 도면 ``{key: 번호}``. 주문 전체가 막혔으면 모든 도면이다."""
        block = blocked(self.sd)
        return dict(self.numbers) if block.whole else {row["key"]: row["no"] for row in blocked_entries(self.sd, block=block)}

    @property
    def in_production(self) -> bool:
        """생산 단계 주문인지. 이때만 완료한 사람과 반장에게까지 멈춤을 보낸다."""
        return read_main_stage(self.order) == STAGE_PRODUCTION

    def extra_people(self, keys: dict[str, Any]) -> set[int]:
        """생산 단계 주문이면 그 도면을 완료한 사람과 그 공장 반장 · 생산팀 모두, 아니면 빈 것."""
        if not self.in_production:
            return set()
        here = present_factories(self.sd)
        return (set(people(self.marks, keys, done=True)) | set(self.lead_ids(here)) | set(self.staff_ids(here)))

    def only_workers(self, uids: Iterable[int]) -> set[int]:
        """작업하던 사람만 남긴다. 완료한 사람이나 반장으로서 멈춤을 받은 사람에게는 풀렸다는 띠를 보내지 않는다."""
        uids = set(uids)
        extra = self.extra_people(self.numbers) if uids else set()
        working = people(self.marks, self.numbers, done=False) if extra else {}
        return {uid for uid in uids if uid in working or uid not in extra}

    def close_stale_revising(self) -> set[int]:
        """까닭이 사라졌는데 아직 확인을 안 누른 '도면 수정 중' 알람을 닫고, 닫힌 사람을 돌려준다.

        작업하던 사람의 것은 그 사람 도면이 풀리면 닫고, 완료한 사람과 반장의 것은 막힌 도면이 하나도 없을 때 닫는다.
        """
        pending = self.sent(floor_alarm_text.STOP_REVISING, open_only=True)
        if not pending:
            return set()
        now_blocked = self.blocked_keys()
        still = set(people(self.marks, now_blocked, done=False)) | (self.extra_people(now_blocked) if now_blocked else set())
        gone = {uid for uid in pending if uid not in still}
        self.close(row for uid in gone for row in pending[uid])
        return gone

    def close_given(self, uid: Any, part: str) -> None:
        """받은 사람이 그 파트 도면에서 다 빠졌으면 확인을 안 누른 '새 일' 알람을 닫는다."""
        mine = [row for row in self.sent(floor_alarm_text.NEW_GIVEN, open_only=True).get(uid, []) if T.given_part_in(row[0].title, part)]
        if mine and uid not in people(self.marks, self.numbers, done=False, part=part):
            self.close(mine)

    def lead_ids(self, factories: Iterable[Any]) -> list[int]:
        wanted = {f for f in factories if f} or {DEFAULT_FACTORY}
        return [int(u.id) for u in self.reads.leads() if (account_production_factory(u) or DEFAULT_FACTORY) in wanted]

    def staff_ids(self, factories: Iterable[Any]) -> list[int]:
        """그 공장 생산팀 계정 모두. 공장 태블릿에 누가 들어가 있든 멈춤이 울리게 한다."""
        wanted = {f for f in factories if f} or {DEFAULT_FACTORY}
        return [int(u.id) for u in self.reads.factory_staff() if account_production_factory(u) in wanted]

    def factories(self) -> tuple[int, ...]:
        """알릴 공장. 재료에 적힌 공장 → 누른 생산팀 계정의 공장 → 주문 도면이 있는 공장 → 1공장 차례로 찾는다."""
        given = self.m.get("factories") or ([self.m["factory"]] if self.m.get("factory") else [])
        if given:
            return tuple(given)
        own = self.note["by_factory"] if "by_factory" in self.note else actor_factory(self._actor())
        return (own,) if own else (present_factories(self.sd) or (DEFAULT_FACTORY,))


def _given(c: _Case) -> None:
    key, part = str(c.m.get("drawing_key") or ""), str(c.m.get("part") or "")
    for uid in c.m.get("to") or []:
        c.add(uid, floor_alarm_text.NEW_GIVEN, partial(T.given, c.scene([c.numbers.get(key)], part)), numbers=[n for n in (c.numbers.get(key),) if n],
              render=lambda nums, lang: T.given(c.scene(nums, part), lang))


def _taken(c: _Case) -> None:
    key, part = str(c.m.get("drawing_key") or ""), str(c.m.get("part") or "")
    to_name, self_take = str(c.m.get("to_name") or ""), bool(c.m.get("self"))

    def render(nums: Iterable[int], lang: str) -> tuple[str, str]:
        return T.taken(c.scene(nums, part), to_name=to_name, self_take=self_take, lang=lang)

    for uid in c.m.get("to") or []:
        c.add(uid, floor_alarm_text.STOP_TAKEN, partial(render, [c.numbers.get(key)]), numbers=[n for n in (c.numbers.get(key),) if n], render=render)
        c.close_given(uid, part)


def _mark_notice(ntype: str, text: Callable[[T.Scene], tuple[str, str]]) -> Callable[[_Case], None]:
    def run(c: _Case) -> None:
        key, part = str(c.m.get("drawing_key") or ""), str(c.m.get("part") or "")
        for uid in c.m.get("to") or []:
            c.add(uid, ntype, partial(text, c.scene([c.numbers.get(key)], part)))
            if ntype == T.NOTICE_START_CANCELLED:
                c.close_given(uid, part)
    return run


def _drawing_replaced(c: _Case) -> None:
    given = c.m.get("numbers") if isinstance(c.m.get("numbers"), dict) else {}
    keys = {str(k): given.get(k) for k in c.m.get("drawing_keys") or []}
    working, finished = people(c.marks, keys, done=False), people(c.marks, keys, done=True)
    waited = c.sent(floor_alarm_text.STOP_REVISING)
    asked = {c.m.get("request_user_id")} | {(find_request(c.sd, rid) or {}).get("by_user_id") for rid in c.m.get("request_ids") or []}
    every = [n for n in keys.values() if n]
    gone = c.close_stale_revising()
    here = people(c.marks, c.numbers, done=False) if gone else {}  # 멈춤이 닫히는 사람 가운데 아직 이 주문을 작업 중인 사람
    for uid in asked | {u for u in working if u in waited} | {u for u in gone if u in here}:  # 이미 멈춰 있던 사람과 수정을 요청한 사람
        # 요청한 사람에게는 바뀐 도면 번호를 준다
        mine = working.get(uid) or finished.get(uid) or (None if uid in asked else here.get(uid))
        c.add(uid, T.NOTICE_FIX_APPLIED, partial(T.fix_applied, c.scene(mine or every)))
    team = c.by_drawing_team
    _tell(c, floor_alarm_text.STOP_DRAWING, lambda role, nums: partial(T.stop_drawing, c.scene(nums), drawing_team=team, role=role), keys)
    if not c.in_production:  # 생산 단계가 아니면 완료한 사람은 멈춤 대신 띠를 받는다
        for uid, nums in finished.items():
            if not c.has(uid):
                c.add(uid, T.NOTICE_DRAWING, partial(T.notice_drawing, c.scene(nums)))


def _drawing_revising(c: _Case) -> None:
    now_blocked, picked = c.blocked_keys(), c.material_keys()
    keys = {k: n for k, n in now_blocked.items() if k in picked} if picked else now_blocked
    if not keys:
        return
    pending, team = c.sent(floor_alarm_text.STOP_REVISING, open_only=True), c.by_drawing_team
    _tell(c, floor_alarm_text.STOP_REVISING, lambda role, nums: partial(T.stop_revising, c.scene(nums), drawing_team=team, role=role), keys,
          skip=set(pending))


def _fix_stopped(c: _Case) -> None:
    working = people(c.marks, c.material_keys() or c.numbers, done=False)
    for uid in c.only_workers(c.close_stale_revising()):  # 안 누른 멈춤이 닫힐 때만, 작업하던 사람에게 띠를 보낸다
        c.add(uid, T.NOTICE_UNBLOCKED, partial(T.unblocked, c.scene(working.get(uid) or c.material_keys().values())))


def _fix_rejected(c: _Case) -> None:
    keys = c.material_keys()
    working, waited = people(c.marks, keys, done=False), c.sent(floor_alarm_text.STOP_REVISING)
    c.close_stale_revising()
    for uid in {c.m.get("request_user_id")} | {u for u in working if u in waited}:
        c.add(uid, T.NOTICE_FIX_REJECTED, partial(T.fix_rejected, c.scene(keys.values()), reason=str(c.m.get("reason") or "")))


def _tell(c: _Case, ntype: str, text: Text, keys: dict[str, Any], *, working: Optional[dict[int, set[int]]] = None,
          factories: Iterable[Any] = (), skip: Iterable[int] = ()) -> None:
    """중요한 일을 전체 화면 알람으로 보낸다. 작업 중인 사람 → 완료한 사람 → 그 공장 반장 → 그 공장 생산팀 나머지 차례다.

    ``text(몫, 번호들)`` 은 받는 몫에 맞는 글 짓기를 돌려준다. 완료한 사람부터는 생산 단계 주문일 때만 보내고, 앞 차례에서 받은
    사람은 뺀다. ``factories`` 는 도면이 있는 공장 말고 더 알릴 공장이다(공장을 옮겼을 때의 앞뒤 공장).
    """
    skip = set(skip)
    working = people(c.marks, keys, done=False) if working is None else working
    for uid, nums in working.items():
        if uid not in skip and not c.has(uid):
            c.add(uid, ntype, text(T.WORKER, nums), numbers=nums)
    if not c.in_production:
        return
    for uid, nums in people(c.marks, keys, done=True).items():
        if uid not in skip and not c.has(uid):
            c.add(uid, ntype, text(T.DONE, nums), numbers=nums)
    every = sorted({n for n in keys.values() if isinstance(n, int)})
    where = set(present_factories(c.sd)) | {f for f in factories if f}
    for uid in c.lead_ids(where):
        if uid not in skip and not c.has(uid):
            c.add(uid, ntype, text(T.LEAD, every), numbers=every)
    # 공장 태블릿은 여럿이 돌려 써서 켜진 계정이 위 차례에 없을 수 있다. 그래도 화면이 울리도록 생산팀 모두에게 보낸다.
    # 글은 반장 것과 같고, 폰 알림은 걸지 않는다.
    for uid in c.staff_ids(where):
        if uid not in skip and not c.has(uid):
            c.add(uid, ntype, text(T.LEAD, every), numbers=every, quiet=True)


def _order_stop(ntype: str, text: Callable[[_Case, str], Callable[..., tuple[str, str]]]) -> Callable[[_Case], None]:
    """보류 · 주문 취소처럼 주문 전체에 걸친 일. 주문 도면을 모두 본다."""
    def run(c: _Case) -> None:
        _tell(c, ntype, lambda role, _nums: text(c, role), c.numbers)
    return run


def _factory_moved(c: _Case) -> None:
    """도면을 다른 공장으로 옮긴 일. 옮기기 전과 뒤 공장의 반장이 모두 받는다. 아직 안 보낸 시트만 옮겼으면 알리지 않는다."""
    keys = c.material_keys()
    if not keys:
        return
    moved = [f for f in [*(c.m.get("from_factories") or []), c.m.get("to_factory")] if f]
    _tell(c, floor_alarm_text.STOP_FACTORY, lambda role, nums: partial(T.stop_factory, c.scene(nums), factory=c.m.get("to_factory"), role=role),
          keys, factories=moved)


def _item_cancelled(c: _Case) -> None:
    """품목 취소. 이번에 빠지는 도면을 작업하던 사람에게 알리고, 빠지는 도면을 모르면 그 주문을 작업 중인 사람 모두에게 알린다.

    취소와 같은 트랜잭션에서 작업이 이미 멈춤으로 닫히므로, 그때 닫힌 사람(재료 ``stopped``)도 작업하던 사람으로 본다.
    """
    keys = c.material_keys() or c.numbers
    working = people(c.marks, keys, done=False)
    for uid in c.m.get("stopped") or []:
        working.setdefault(uid, set())
    _tell(c, floor_alarm_text.STOP_CANCELLED, lambda role, _nums: partial(T.stop_cancelled, c.scene(), item=True, role=role), keys, working=working)


def _hold(c: _Case) -> None:
    """보류. 재료에 제품(``items``)이 있으면 그 제품의 도면을 만들던 사람에게만 멈추라고 한다."""
    items = tuple(c.m.get("items") or ())
    _tell(c, floor_alarm_text.STOP_HOLD, lambda role, _nums: partial(T.stop_hold, c.scene(), reason=str(c.m.get("reason") or ""), items=items, role=role),
          c.material_keys() if "drawing_keys" in c.m else c.numbers)


def _hold_released(c: _Case) -> None:
    """보류 풀림. 제품 몇 개만 풀렸으면 그 도면을 만들던 사람에게만 알린다. 아직 보류한 도면(``left_keys``)도 맡은 사람의 멈춤 알람은 닫지 않는다."""
    pending, told, items = c.sent(floor_alarm_text.STOP_HOLD, open_only=True), set(c.sent(floor_alarm_text.STOP_HOLD)), tuple(c.m.get("items") or ())
    if "drawing_keys" in c.m:
        freed = people(c.marks, c.material_keys(), done=False)
        left = people(c.marks, {key: None for key in c.m.get("left_keys") or []}, done=False)
        pending, told = {uid: rows for uid, rows in pending.items() if uid in freed and uid not in left}, told & set(freed)
    for rows in pending.values():
        c.close(rows)
    for uid in c.only_workers(told | set(pending)):  # 보류 알람을 받았던 사람과 안 누른 채 닫히는 사람
        c.add(uid, T.NOTICE_HOLD_RELEASED, partial(T.hold_released, c.scene(), items=items))


def _date_changed(c: _Case) -> None:
    today = c.reads.today
    near = any(0 <= (day - today).days <= DATE_NEAR_DAYS for day, _kind in order_ship_dates(c.order))
    if read_main_stage(c.order) != STAGE_PRODUCTION or not near or T.pulled_forward(c.m.get("detail"), today) is False:
        return
    # 공정을 시작하기 전인 외주 시공 주문은 우리 공장에서 만들지 않아 생산 화면에 없으므로 알리지 않는다
    if unmade_outsource(c.reads.db, c.order):
        return
    done_map = step_done_map(c.sd)
    left = [part for part in PRODUCTION_WORK_STEP_KEYS if not done_map.get(part)]  # 엣지는 일을 막지 않아 남은 공정에 넣지 않는다
    # 받는 사람 셋(작업 중 · 완료 · 반장)이 모두 같은 글을 받는다
    text = partial(T.date_changed, c.scene(), detail=str(c.m.get("detail") or ""), left_parts=left)
    _tell(c, floor_alarm_text.STOP_DATE, lambda _role, _nums: text, c.numbers)


def _defect(c: _Case) -> None:
    for uid in c.lead_ids(c.factories()):
        c.add(uid, T.NOTICE_DEFECT, partial(T.defect, c.scene(), label=str(c.m.get("label") or "")))


def _rework(c: _Case) -> None:
    sheets = len({k for k in c.m.get("drawing_keys") or [] if k})
    for uid in c.lead_ids(c.factories()):
        c.add(uid, T.NOTICE_REWORK, partial(T.rework, c.scene(), sheets=sheets, steps=c.m.get("steps") or ()))


_RULES: dict[str, Callable[[_Case], None]] = {
    "given": _given,
    "taken": _taken,
    "start_cancelled": _mark_notice(T.NOTICE_START_CANCELLED, T.start_cancelled),
    "done_cancelled": _mark_notice(T.NOTICE_DONE_CANCELLED, T.done_cancelled),
    "drawing_replaced": _drawing_replaced,
    "drawing_revising": _drawing_revising,
    "fix_stopped": _fix_stopped,
    "fix_rejected": _fix_rejected,
    "hold": _hold,
    "hold_released": _hold_released,
    "cancelled": _order_stop(floor_alarm_text.STOP_CANCELLED, lambda c, role: partial(T.stop_cancelled, c.scene(), role=role)),
    "item_cancelled": _item_cancelled,
    "factory_moved": _factory_moved,
    "date_changed": _date_changed,
    "defect": _defect,
    "rework": _rework,
}
KINDS: tuple[str, ...] = tuple(_RULES)


def plan(reads: Reads, note: dict[str, Any]) -> Plan:
    """적어 둔 사건 하나에서 만들 알람과 닫을 알람을 정한다. 주문이 없거나 ERP 주문이 아니면 빈 것."""
    rule = _RULES.get(str(note.get("kind") or ""))
    order = reads.order(int(note["order_id"])) if rule is not None else None
    if order is None or not getattr(order, "is_erp_order", False):
        return Plan()
    case = _Case(reads, note, order)
    rule(case)
    return case.finish()
