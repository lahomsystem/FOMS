"""현장 알람을 만들 때 필요한 주문 · 사람 · 표시 줄을 한 번씩만 읽어 두고, 받을 수 있는 사람인지 가린다."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Iterable, Optional

from foms.areas.production_base.queries.floor_alarm_text import merge_head
from foms.areas.production_base.schemas.floor_alarm_reads import RECENT_HOURS, Alarm
from foms.areas.production_base.service import floor_alarm_text as T
from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_constants import (
    account_production_factory,
)
from foms.areas.production_base.service.lang import user_lang
from foms.areas.production_base.service.part_access import (
    VIEW_PART,
    VIEW_SUB,
    part_view_mode,
)
from foms.areas.production_base.service.part_constants import MARK_STATE_NEED
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.write_access import can_write_production
from foms.services.auth.freelancer_lists import is_list_freelancer
from models import Notification, NotificationUserState, Order, User

MERGE_SECONDS = 60


def make_alarm(user: Any, uid: int, ntype: str, text: Callable[..., tuple[str, str]], numbers: Iterable[int] = (),
               render: Optional[Callable[..., tuple[str, str]]] = None, quiet: bool = False) -> Alarm:
    """받는 사람의 언어로 글을 지은 알람. ``text(lang=…)`` 는 (제목, 본문), ``render(번호들, lang)`` 은 알람을 합칠 때 다시 짓는 함수다."""
    lang = user_lang(user)
    title, message = text(lang=lang)
    bound = None if render is None else (lambda nums, _r=render, _lang=lang: _r(nums, _lang))
    return Alarm(uid, ntype, title, message, tuple(sorted(set(numbers))), bound, quiet)


def can_receive(user: Any) -> bool:
    """현장 알람을 받을 수 있는 사람인지. 엉뚱한 직원에게 퍼지지 않게 모든 알람이 이 함수를 거친다."""
    if user is None or getattr(user, "is_active", None) is not True or getattr(user, "partner_org_id", None) is not None:
        return False
    if not can_write_production(user) or is_list_freelancer(user):  # 프리랜서 설정은 영업팀만 읽으므로 생산 사람에게는 쿼리가 늘지 않는다
        return False
    mode = part_view_mode(user)
    return mode in (VIEW_PART, VIEW_SUB)  # 관리자(VIEW_ADMIN)는 받지 않는다


def actor_factory(actor: Any) -> Optional[int]:
    """누른 사람의 공장. 생산팀 계정이 아니면 None 이고, 그때는 주문 도면의 공장을 쓴다."""
    if actor is None or getattr(actor, "role", None) == "ADMIN":
        return None
    return account_production_factory(actor)


class Reads:
    """``flush`` 한 번에 쓰는 주문 · 사람 · 반장 · 표시 줄 · 앞 알람을 한 번씩만 읽어 둔다."""

    def __init__(self, db: Any, now: datetime.datetime, today: datetime.date) -> None:
        self.db, self.now, self.today = db, now, today
        self._orders: dict[int, Any] = {}
        self._users: dict[int, Any] = {}
        self._marks: dict[int, list[Any]] = {}
        self._recent: dict[int, list[tuple[Any, Any]]] = {}
        self._leads: Optional[list[Any]] = None
        self._staff: Optional[list[Any]] = None
        self._live: Optional[list[Any]] = None
        #: 이 ``flush`` 에서 이미 보낸 멈춤 ``(주문, 사람, 종류)``. 한 번 누른 일에 사건이 여럿 적혀도 한 사람에게 하나만 보낸다.
        self.told: set[tuple[int, int, str]] = set()

    def order(self, order_id: int) -> Any:
        if order_id not in self._orders:
            self._orders[order_id] = self.db.get(Order, order_id)
        return self._orders[order_id]

    def users(self, ids: Iterable[Any]) -> dict[int, Any]:
        """사람 행(없는 번호는 None). 아직 안 읽은 번호만 모아 한 번에 읽는다."""
        wanted = {int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)}
        missing = sorted(wanted - set(self._users))
        if missing:
            found = {int(u.id): u for u in self.db.query(User).filter(User.id.in_(missing)).all()}
            self._users.update({uid: found.get(uid) for uid in missing})
        return {uid: self._users[uid] for uid in wanted}

    def leads(self) -> list[Any]:
        """알람을 받을 수 있는 켜진 반장 계정."""
        if self._leads is None:
            rows = self.db.query(User).filter(User.production_lead.is_(True), User.is_active.is_(True)).all()
            self._users.update({int(u.id): u for u in rows})
            self._leads = [u for u in rows if can_receive(u)]
        return self._leads

    def _live_staff(self) -> list[Any]:
        """협력사를 뺀 켜진 직원 계정 모두. ``flush`` 마다 한 번만 읽는다."""
        if self._live is None:
            self._live = self.db.query(User).filter(User.is_active.is_(True), User.partner_org_id.is_(None)).all()
            self._users.update({int(u.id): u for u in self._live})
        return self._live

    def factory_staff(self) -> list[Any]:
        """알람을 받을 수 있는 켜진 생산팀 계정. 멈춤 알람을 그 공장 생산팀 모두로 넓힐 때 쓴다."""
        if self._staff is None:
            self._staff = [u for u in self._live_staff() if account_production_factory(u) is not None and can_receive(u)]
        return self._staff


    def marks(self, order_id: int) -> list[Any]:
        if order_id not in self._marks:
            self._marks[order_id] = order_marks(self.db, order_id)
        return self._marks[order_id]

    def recent(self, order_id: int) -> list[tuple[Any, Any]]:
        """그 주문의 최근 72시간 생산 알람 ``(알림 줄, 받는 사람 상태)``, 오래된 것부터."""
        if order_id not in self._recent:
            since = self.now - datetime.timedelta(hours=RECENT_HOURS)
            self._recent[order_id] = (
                self.db.query(Notification, NotificationUserState)
                .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
                .filter(Notification.order_id == order_id, Notification.created_at >= since,
                        Notification.notification_type.like(T.LIKE_PATTERN, escape=T.LIKE_ESCAPE))
                .order_by(Notification.id.asc()).all())
        return self._recent[order_id]

    def remember(self, order_id: int, notification: Any, state: Any) -> None:
        """방금 만든 알람을 읽어 둔 목록에 더해, 같은 ``flush`` 의 다음 사건이 합치거나 닫을 수 있게 한다.

        아직 안 읽은 주문이면 그대로 둔다. 나중에 읽을 때 같이 읽힌다.
        """
        if order_id in self._recent:
            self._recent[order_id].append((notification, state))


def people(marks: Iterable[Any], key_numbers: dict[str, Any], *, done: bool, part: Optional[str] = None) -> dict[int, set[int]]:
    """그 도면들에서 작업 중인 사람(``done`` 거짓) 또는 자기 몫을 끝낸 사람(참) → 도면 번호들."""
    out: dict[int, set[int]] = {}
    for row in marks:
        key = getattr(row, "drawing_key", None)
        if key not in key_numbers or (part is not None and row.part != part):
            continue
        if not done and str(getattr(row, "state", "")) != MARK_STATE_NEED:
            continue
        for item in mc.crew_of(row):
            uid = item.get("uid")
            if uid is not None and mc.is_done(item) == done:
                out.setdefault(int(uid), set()).update(n for n in (key_numbers[key],) if n)
    return out


def merge_target(reads: Reads, order_id: Any, actor_id: Any, alarm: Alarm) -> Any:
    """합칠 앞 알람 — 60초 안에 같은 사람이 같은 주문으로 같은 사람에게 보낸, 아직 안 누른 같은 종류의 알람. 없으면 None."""
    if alarm.render is None or order_id is None:
        return None
    head = merge_head(alarm.title)
    for notif, state in reversed(reads.recent(int(order_id))):
        if (notif.notification_type == alarm.ntype and state.user_id == alarm.user_id and state.ack_at is None
                and state.archived_at is None and notif.created_by_user_id == actor_id and merge_head(notif.title) == head
                and (reads.now - notif.created_at).total_seconds() <= MERGE_SECONDS):
            return notif
    return None
