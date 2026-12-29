"""생산 현장 알람 — 누가 · 무엇을 받나(설계서 2026-11-28 생산 현장 알람 §4-3 받는 사람 · §4-5 받는 사람 문 · §2-2 까닭이 풀리면 닫기).

적어 둔 사건 하나(:func:`plan`) → 만들 알람(:class:`Alarm`) · 닫을 알람. 읽기는 :class:`Reads` 가 한 번의 ``flush`` 안에서 주문 · 사람 ·
표시 줄 · 앞 알람을 **한 번씩만** 읽어 준다(§4-10). 줄을 만들고 보내는 일은 :mod:`foms.services.production.floor_alarm` 몫이다.

* **작업 중인 사람** = 지금 확정 도면의 표시 줄(``NEED``)에서 자기 몫 완료가 없는 사람(:func:`~.floor_alarm_reads.people`). 옛 도면 key 줄은
  이력이라 세지 않는다(도면이 새 도면으로 바뀐 사건만 옛 key 줄을 본다).
* **받는 사람 문**(:func:`~.floor_alarm_reads.can_receive`) 을 지난 사람만 받는다. 관리자는 받지 않는다(사장님 2026-12-14). 누른 사람 본인은 늘
  뺀다. 팀 · 역할 · 전체 길은 없다 — 늘 사람 지정.
* **닫기** = 안 누른 알람의 까닭이 사라지면 보관(``archived_at``)으로 닫는다 — 지금 막힌 도면을 아직 작업 중인 사람의 것은 남긴다.
* **중요한 일 여섯**(2026-12-09 사장님 결정 — 도면 바뀜 · 도면 수정 중 · 주문 · 품목 취소 · 보류 · 다른 공장으로 옮김 · 시공일 당겨짐)은
  생산 단계 주문이면 작업 중인 사람에 더해 **그 도면을 완료한 사람 · 그 주문 공장 반장**도 전체 화면으로 받는다(:func:`_tell`). 한 사람은
  한 일에 알람 하나 — 앞 차례에서 이미 받았으면 뺀다. 풀림 띠(보류 풀림 · 수정 취소)는 지금처럼 작업하던 사람에게만 간다.
  2026-12-10 부터는 그 공장 생산팀 나머지 계정도 모두 받는다(공장 태블릿을 여럿이 돌려 쓰므로 — 폰 알림은 없이 화면만).
  관리자는 12-10 에 넣었다가 2026-12-14 사장님 지시로 다시 뺐다(생산 사이렌 · 생산 알람 모두 안 받음).
"""

from __future__ import annotations

import datetime
from functools import partial
from typing import Any, Callable, Iterable, Optional

from foms.services.orders.drawing_factory import present_factories
from foms.services.orders.drawing_fix import blocked, blocked_entries
from foms.services.orders.drawing_fix_requests import find_request
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.state_axes import read_main_stage
from foms.services.production import floor_alarm_text as T
from foms.services.production.factory_constants import DEFAULT_FACTORY, account_production_factory
from foms.services.production.floor_alarm_reads import (
    MERGE_SECONDS,
    RECENT_HOURS,
    SENT_HOURS,
    Alarm,
    Plan,
    Reads,
    actor_factory,
    can_receive,
    is_open,
    make_alarm,
    people,
)
from foms.services.production.order_card import alarm_numbers
from foms.services.production.separate_rows import unmade_outsource
from foms.services.production.ship_dates import due_day, kind_word, order_ship_dates
from foms.services.production.steps import PRODUCTION_WORK_STEP_KEYS, step_done_map

#: 시공일 임박 띠(#12) — 바뀐 뒤 출고일이 오늘부터 이 날 수 안일 때만.
DATE_NEAR_DAYS = 2
STAGE_PRODUCTION = "PRODUCTION"
#: 한 번의 ``flush`` 안에서 같은 주문 · 같은 사람에게 한 번만 가는 멈춤(공장 옮김처럼 한 번 누름에 사건이 여럿 적혀도 하나만).
_ONCE_TYPES = frozenset((T.STOP_DRAWING, T.STOP_REVISING, T.STOP_HOLD, T.STOP_CANCELLED, T.STOP_FACTORY, T.STOP_DATE))


class _Case:
    """사건 하나를 푸는 자리 — 주문 · 재료 · 누른 사람과 알람 더하기 · 닫기."""

    def __init__(self, reads: Reads, note: dict[str, Any], order: Any) -> None:
        self.reads, self.note, self.order = reads, note, order
        # (받는 사람, 종류, 글 짓기, 번호, 다시 짓기, 관리자도 받는지, 폰 알림 빼기) — 받는 사람 문 · 언어는 끝에 한 번에 본다(사람 읽기 1)
        self._wanted: list[tuple[Any, str, Callable[..., tuple[str, str]], tuple[int, ...], Any, bool, bool]] = []
        self.sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        self.m: dict[str, Any] = note.get("m") or {}
        self.actor_id, self.actor_name = note.get("by"), str(note.get("by_name") or "")
        self.plan = Plan()
        # 지금 도면 {key: 번호} — 도면 0장 주문은 주문 카드 {'@order': None}(번호 없이 그 작업자도 받는다, 2026-11-28 흐름 §3-5)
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
        """누른 사람이 도면팀인지 — 적을 때 본 팀이 있으면 그 값(쿼리 0), 없으면(이름만 받은 자리) 사람을 읽는다."""
        team = self.note["by_team"] if "by_team" in self.note else getattr(self._actor(), "team", None)
        return normalize_team(team) == "DRAWING"

    def material_keys(self) -> dict[str, Any]:
        """재료의 도면(``drawing_keys`` 또는 ``numbers``) → ``{key: 번호}``(지금 도면에 없는 key 는 번호 None)."""
        keys = [str(k) for k in self.m.get("drawing_keys") or [] if k]
        if not keys and isinstance(self.m.get("numbers"), (list, tuple)):
            by_no = {no: key for key, no in self.numbers.items()}
            keys = [by_no[n] for n in self.m["numbers"] if n in by_no]
        return {key: self.numbers.get(key) for key in keys}

    def add(self, uid: Any, ntype: str, text: Callable[..., tuple[str, str]], *, numbers: Iterable[int] = (),
            render: Optional[Callable[..., tuple[str, str]]] = None, quiet: bool = False) -> None:
        """알람 후보 하나를 더한다(본인 · 같은 종류 겹침은 뺀다) — 받는 사람 문 · 언어는 :meth:`finish` 가 본다.
        ``text(lang=…)`` 는 (제목, 본문)을 그 언어로 짓는다(재료는 지금 묶어 둔다 — ``partial(T.given, 장면)``).
        ``quiet`` = 공장 전체로 넓혀서 받는 사람 — 폰 알림을 걸지 않는다(설계서 2026-12-10)."""
        again = any(w[0] == uid and w[1] == ntype for w in self._wanted)
        if isinstance(uid, int) and not isinstance(uid, bool) and uid != self.actor_id and not again:
            self._wanted.append((uid, ntype, text, tuple(sorted(set(numbers))), render, quiet))

    def has(self, uid: Any) -> bool:
        """이 사건에서 이미 알람을 받기로 한 사람인지(종류 상관없이 — 한 사람에게 한 일로 알람 하나)."""
        return any(w[0] == uid for w in self._wanted)

    def finish(self) -> Plan:
        """후보의 사람들을 한 번에 읽어 받는 사람 문을 지난 알람만 남긴다 — 글은 그 사람 언어로(설계서 2026-12-03 현장 알람 영어 §4-1)."""
        users = self.reads.users(w[0] for w in self._wanted)
        for uid, ntype, text, numbers, render, quiet in self._wanted:
            if not can_receive(users.get(uid)):
                continue
            if ntype in _ONCE_TYPES:  # 같은 flush 의 앞 사건이 이미 보낸 멈춤이면 뺀다
                seen = (int(self.order.id), int(uid), ntype)
                if seen in self.reads.told:
                    continue
                self.reads.told.add(seen)
            self.plan.alarms.append(make_alarm(users.get(uid), uid, ntype, text, numbers, render, quiet))
        return self.plan

    def sent(self, ntype: str, *, open_only: bool = False, hours: int = SENT_HOURS) -> dict[int, list[tuple[Any, Any]]]:
        """그 종류 알람이 이 주문으로 나갔던 사람 → 줄들(``open_only`` = 안 누른 것만 · 72시간 안)."""
        since = self.reads.now - datetime.timedelta(hours=RECENT_HOURS if open_only else hours)
        out: dict[int, list[tuple[Any, Any]]] = {}
        for notif, state in self.reads.recent(int(self.order.id)):
            if notif.notification_type == ntype and notif.created_at >= since and (not open_only or is_open(state)):
                out.setdefault(int(state.user_id), []).append((notif, state))
        return out

    def close(self, rows: Iterable[tuple[Any, Any]]) -> None:
        self.plan.close.extend(row for row in rows if row not in self.plan.close)

    def blocked_keys(self) -> dict[str, Any]:
        """지금(쓰기 뒤) 막힌 도면 ``{key: 번호}`` — 주문 통째면 전부(도면 판 막힘과 같은 판정)."""
        block = blocked(self.sd)
        return dict(self.numbers) if block.whole else {row["key"]: row["no"] for row in blocked_entries(self.sd, block=block)}

    @property
    def in_production(self) -> bool:
        """생산 단계 주문인지 — 완료한 사람 · 반장에게 멈춤을 넓히는 문(2026-12-09)."""
        return read_main_stage(self.order) == STAGE_PRODUCTION

    def extra_people(self, keys: dict[str, Any]) -> set[int]:
        """그 도면을 완료한 사람 + 그 주문 공장 반장 · 생산팀 모두(생산 단계 주문일 때만 — 아니면 빈 것)."""
        if not self.in_production:
            return set()
        here = present_factories(self.sd)
        return (set(people(self.marks, keys, done=True)) | set(self.lead_ids(here)) | set(self.staff_ids(here)))

    def only_workers(self, uids: Iterable[int]) -> set[int]:
        """풀림 띠(#9 · #20)를 받을 사람 — 완료한 사람 · 반장으로만 멈춤을 받았던 사람은 뺀다(띠는 지금처럼 작업하던 사람에게만)."""
        uids = set(uids)
        extra = self.extra_people(self.numbers) if uids else set()
        working = people(self.marks, self.numbers, done=False) if extra else {}
        return {uid for uid in uids if uid in working or uid not in extra}

    def close_stale_revising(self) -> set[int]:
        """안 누른 '도면 수정 중' 멈춤 알람 가운데 까닭이 사라진 것(지금 막힌 도면을 작업 중이지 않은 사람 것)을 닫는다. 완료한 사람 ·
        반장의 것은 막힌 도면이 하나라도 남아 있는 동안 남긴다."""
        pending = self.sent(T.STOP_REVISING, open_only=True)
        if not pending:
            return set()
        now_blocked = self.blocked_keys()
        still = set(people(self.marks, now_blocked, done=False)) | (self.extra_people(now_blocked) if now_blocked else set())
        gone = {uid for uid in pending if uid not in still}
        self.close(row for uid in gone for row in pending[uid])
        return gone

    def close_given(self, uid: Any, part: str) -> None:
        """받은 사람이 그 파트 도면에서 다 빠졌으면 안 누른 '새 일' 알람을 닫는다(띠 없음 — §2-2)."""
        mine = [row for row in self.sent(T.NEW_GIVEN, open_only=True).get(uid, []) if T.given_part_in(row[0].title, part)]
        if mine and uid not in people(self.marks, self.numbers, done=False, part=part):
            self.close(mine)

    def lead_ids(self, factories: Iterable[Any]) -> list[int]:
        wanted = {f for f in factories if f} or {DEFAULT_FACTORY}
        return [int(u.id) for u in self.reads.leads() if (account_production_factory(u) or DEFAULT_FACTORY) in wanted]

    def staff_ids(self, factories: Iterable[Any]) -> list[int]:
        """그 공장 생산팀 계정 모두(받는 사람 문을 지난 사람) — 공장 태블릿에 누가 들어가 있든 멈춤이 울리게(사장님 2026-12-10)."""
        wanted = {f for f in factories if f} or {DEFAULT_FACTORY}
        return [int(u.id) for u in self.reads.factory_staff() if account_production_factory(u) in wanted]

    def factories(self) -> tuple[int, ...]:
        """재료의 공장(``factories`` · ``factory``) → 없으면 누른 생산팀 계정의 공장 → 주문 도면이 있는 공장 → 1공장."""
        given = self.m.get("factories") or ([self.m["factory"]] if self.m.get("factory") else [])
        if given:
            return tuple(given)
        own = self.note["by_factory"] if "by_factory" in self.note else actor_factory(self._actor())
        return (own,) if own else (present_factories(self.sd) or (DEFAULT_FACTORY,))


def _given(c: _Case) -> None:
    key, part = str(c.m.get("drawing_key") or ""), str(c.m.get("part") or "")
    for uid in c.m.get("to") or []:
        c.add(uid, T.NEW_GIVEN, partial(T.given, c.scene([c.numbers.get(key)], part)), numbers=[n for n in (c.numbers.get(key),) if n],
              render=lambda nums, lang: T.given(c.scene(nums, part), lang))


def _taken(c: _Case) -> None:
    key, part = str(c.m.get("drawing_key") or ""), str(c.m.get("part") or "")
    to_name, self_take = str(c.m.get("to_name") or ""), bool(c.m.get("self"))

    def render(nums: Iterable[int], lang: str) -> tuple[str, str]:
        return T.taken(c.scene(nums, part), to_name=to_name, self_take=self_take, lang=lang)

    for uid in c.m.get("to") or []:
        c.add(uid, T.STOP_TAKEN, partial(render, [c.numbers.get(key)]), numbers=[n for n in (c.numbers.get(key),) if n], render=render)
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
    waited = c.sent(T.STOP_REVISING)
    asked = {c.m.get("request_user_id")} | {(find_request(c.sd, rid) or {}).get("by_user_id") for rid in c.m.get("request_ids") or []}
    every = [n for n in keys.values() if n]
    gone = c.close_stale_revising()
    here = people(c.marks, c.numbers, done=False) if gone else {}  # 멈춤이 닫히는 사람 가운데 아직 이 주문을 작업 중인 사람(통째 막힘이 풀림)
    for uid in asked | {u for u in working if u in waited} | {u for u in gone if u in here}:  # #16 — 이미 멈춰 있던 일 · 요청한 사람
        mine = working.get(uid) or finished.get(uid) or (None if uid in asked else here.get(uid))  # 요청한 사람은 바뀐 도면 번호
        c.add(uid, T.NOTICE_FIX_APPLIED, partial(T.fix_applied, c.scene(mine or every)))
    team = c.by_drawing_team
    _tell(c, T.STOP_DRAWING, lambda role, nums: partial(T.stop_drawing, c.scene(nums), drawing_team=team, role=role), keys)  # #5 · #6
    if not c.in_production:  # 생산 단계가 아니면 완료한 사람은 지금처럼 띠(#6)
        for uid, nums in finished.items():
            if not c.has(uid):
                c.add(uid, T.NOTICE_DRAWING, partial(T.notice_drawing, c.scene(nums)))


def _drawing_revising(c: _Case) -> None:
    now_blocked, picked = c.blocked_keys(), c.material_keys()
    keys = {k: n for k, n in now_blocked.items() if k in picked} if picked else now_blocked
    if not keys:
        return
    pending, team = c.sent(T.STOP_REVISING, open_only=True), c.by_drawing_team
    _tell(c, T.STOP_REVISING, lambda role, nums: partial(T.stop_revising, c.scene(nums), drawing_team=team, role=role), keys,
          skip=set(pending))


def _fix_stopped(c: _Case) -> None:
    working = people(c.marks, c.material_keys() or c.numbers, done=False)
    for uid in c.only_workers(c.close_stale_revising()):  # #20 — 안 누른 멈춤 알람이 닫힐 때만(작업하던 사람에게만 띠)
        c.add(uid, T.NOTICE_UNBLOCKED, partial(T.unblocked, c.scene(working.get(uid) or c.material_keys().values())))


def _fix_rejected(c: _Case) -> None:
    keys = c.material_keys()
    working, waited = people(c.marks, keys, done=False), c.sent(T.STOP_REVISING)
    c.close_stale_revising()
    for uid in {c.m.get("request_user_id")} | {u for u in working if u in waited}:
        c.add(uid, T.NOTICE_FIX_REJECTED, partial(T.fix_rejected, c.scene(keys.values()), reason=str(c.m.get("reason") or "")))


Text = Callable[[str, Iterable[int]], Callable[..., tuple[str, str]]]


def _tell(c: _Case, ntype: str, text: Text, keys: dict[str, Any], *, working: Optional[dict[int, set[int]]] = None,
          factories: Iterable[Any] = (), skip: Iterable[int] = ()) -> None:
    """중요한 일 하나를 전체 화면으로 — 작업 중인 사람 → 그 도면을 완료한 사람 → 그 주문 공장 반장(2026-12-09 사장님 결정) → 그 공장
    생산팀 나머지 모두(2026-12-10 사장님 결정 — 폰 알림 없이 태블릿 화면만) 차례. 관리자는 받지 않는다(2026-12-14).

    ``text(몫, 번호들)`` 은 그 몫(:data:`~.floor_alarm_text.WORKER` · ``DONE`` · ``LEAD``)의 글 짓기를 돌려준다. 완료한 사람 · 반장은
    생산 단계 주문일 때만이다. 한 사람은 한 번만 받는다 — 앞 차례(또는 이 사건의 다른 알람)에서 이미 받았으면 뺀다. 반장의 공장은 주문 도면이
    있는 공장 + ``factories``(공장 옮김의 옮기기 전 · 뒤 공장).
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
    # 그 공장 생산팀 나머지 모두 — 공장 태블릿은 여럿이 돌려 써서, 그때 켜진 계정이 위 차례에 없으면 안 울렸다(5904번, 2026-12-10).
    # 글은 반장 글과 같고, 폰 알림은 걸지 않는다(태블릿 화면에서만 — 사장님 2026-12-10).
    for uid in c.staff_ids(where):
        if uid not in skip and not c.has(uid):
            c.add(uid, ntype, text(T.LEAD, every), numbers=every, quiet=True)


def _order_stop(ntype: str, text: Callable[[_Case, str], Callable[..., tuple[str, str]]]) -> Callable[[_Case], None]:
    """주문 통째 일(보류 · 주문 취소) — 주문 도면 전부를 본다."""
    def run(c: _Case) -> None:
        _tell(c, ntype, lambda role, _nums: text(c, role), c.numbers)
    return run


def _factory_moved(c: _Case) -> None:
    """#11 — 옮겨진 도면(안 보낸 시트만 옮겼으면 받는 사람 없음). 반장은 옮기기 전 · 뒤 공장 모두."""
    keys = c.material_keys()
    if not keys:
        return
    moved = [f for f in [*(c.m.get("from_factories") or []), c.m.get("to_factory")] if f]
    _tell(c, T.STOP_FACTORY, lambda role, nums: partial(T.stop_factory, c.scene(nums), factory=c.m.get("to_factory"), role=role),
          keys, factories=moved)


def _item_cancelled(c: _Case) -> None:
    """#10 품목 취소 — 이번 취소로 확정 도면에서 빠지는 장(재료 ``drawing_keys``)을 작업하던 사람에게(사장님 2026-12-02 답 217 ①,
    설계서 §4-9 의 3 "도면을 알 수 있으면 그 도면만으로 좁힌다"). 빠지는 장이 없으면(품목과 안 이어진 도면) 그 주문 도면을 작업 중인 사람
    모두 — 예전처럼. 빠지는 장은 지금 도면에 없어 번호가 없다(글은 번호 없이 같다).

    빠지는 장의 열린 몫은 취소와 같은 tx 에서 '작업 멈춤'으로 닫혀(답 230 ①) 커밋 뒤 이 판정 때는 작업 중이 아니다 — 재료 ``stopped``(이번에
    몫이 닫힌 사람 id)도 작업하던 사람으로 받는다.
    """
    keys = c.material_keys() or c.numbers
    working = people(c.marks, keys, done=False)
    for uid in c.m.get("stopped") or []:
        working.setdefault(uid, set())
    _tell(c, T.STOP_CANCELLED, lambda role, _nums: partial(T.stop_cancelled, c.scene(), item=True, role=role), keys, working=working)


def _hold(c: _Case) -> None:
    """보류. 재료에 제품(``items``)이 있으면 그 제품의 도면을 만들던 사람에게만 멈추라고 한다."""
    items = tuple(c.m.get("items") or ())
    _tell(c, T.STOP_HOLD, lambda role, _nums: partial(T.stop_hold, c.scene(), reason=str(c.m.get("reason") or ""), items=items, role=role),
          c.material_keys() if "drawing_keys" in c.m else c.numbers)


def _hold_released(c: _Case) -> None:
    """보류 풀림. 제품 몇 개만 풀렸으면 그 도면을 만들던 사람에게만 알린다. 아직 보류한 도면(``left_keys``)도 맡은 사람의 멈춤 알람은 닫지 않는다."""
    pending, told, items = c.sent(T.STOP_HOLD, open_only=True), set(c.sent(T.STOP_HOLD)), tuple(c.m.get("items") or ())
    if "drawing_keys" in c.m:
        freed = people(c.marks, c.material_keys(), done=False)
        left = people(c.marks, {key: None for key in c.m.get("left_keys") or []}, done=False)
        pending, told = {uid: rows for uid, rows in pending.items() if uid in freed and uid not in left}, told & set(freed)
    for rows in pending.values():
        c.close(rows)
    for uid in c.only_workers(told | set(pending)):  # 보류 멈춤이 나갔던 사람(24시간 안) + 안 누른 채 닫히는 사람
        c.add(uid, T.NOTICE_HOLD_RELEASED, partial(T.hold_released, c.scene(), items=items))


def _date_changed(c: _Case) -> None:
    today = c.reads.today
    near = any(0 <= (day - today).days <= DATE_NEAR_DAYS for day, _kind in order_ship_dates(c.order))
    if read_main_stage(c.order) != STAGE_PRODUCTION or not near or T.pulled_forward(c.m.get("detail"), today) is False:
        return
    # 별도 시공 ④(설계서 2026-12-03-separate-install-count §9.3) — 공정을 시작하기 전인 외주 시공 주문은 생산 탭에 없다(답 §12-10 "시작 전에만
    # 빼기"). 시공자 칸이 비면 쿼리 0, 아니면 저장된 출고 설정 읽기 1(외주 시공 주문일 때만 지금 회차 읽기 1 더).
    if unmade_outsource(c.reads.db, c.order):
        return
    done_map = step_done_map(c.sd)
    left = [part for part in PRODUCTION_WORK_STEP_KEYS if not done_map.get(part)]  # 엣지는 보기만 — 남은 공정에 안 넣는다
    # 2026-12-09 사장님 결정 — 조건은 그대로, 등급(띠 → 전체 화면)과 받는 사람(반장 → 반장 + 작업한 사람)만 바뀐다. 글은 셋 다 같다.
    text = partial(T.date_changed, c.scene(), detail=str(c.m.get("detail") or ""), left_parts=left)
    _tell(c, T.STOP_DATE, lambda _role, _nums: text, c.numbers)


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
    "cancelled": _order_stop(T.STOP_CANCELLED, lambda c, role: partial(T.stop_cancelled, c.scene(), role=role)),
    "item_cancelled": _item_cancelled,
    "factory_moved": _factory_moved,
    "date_changed": _date_changed,
    "defect": _defect,
    "rework": _rework,
}
KINDS: tuple[str, ...] = tuple(_RULES)


def plan(reads: Reads, note: dict[str, Any]) -> Plan:
    """적어 둔 사건 하나 → 만들 알람 · 닫을 알람. 주문이 없거나 ERP 주문이 아니면 빈 것."""
    rule = _RULES.get(str(note.get("kind") or ""))
    order = reads.order(int(note["order_id"])) if rule is not None else None
    if order is None or not getattr(order, "is_erp_order", False):
        return Plan()
    case = _Case(reads, note, order)
    rule(case)
    return case.finish()


__all__ = ["DATE_NEAR_DAYS", "KINDS", "MERGE_SECONDS", "Alarm", "Plan", "Reads", "actor_factory", "can_receive", "plan"]
