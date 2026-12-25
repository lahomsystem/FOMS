"""오늘 나가야 하는데 아직 안 끝난 주문을 정해진 시각에 반장에게 알린다."""

from __future__ import annotations

import datetime
from functools import partial
from typing import Any, Optional

from sqlalchemy import exists

from foms.areas.production_base.queries import floor_alarm_reads
from foms.areas.production_base.queries.floor_alarm_timed import _customer
from foms.areas.production_base.queries.separate_rows import has_workers, stored_sep_map
from foms.areas.production_base.queries.ship_dates import window_condition
from foms.areas.production_base.schemas.floor_alarm_timed import _PRODUCTION_STAGE_CODES
from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service import floor_alarm_reads as rules
from foms.areas.production_base.service import floor_alarm_text as T
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    account_production_factory,
)
from foms.areas.production_base.service.floor_alarm_reads import make_alarm
from foms.areas.production_base.service.separate_rows import is_outsource_order
from foms.areas.production_base.service.ship_dates import order_ship_dates
from foms.services.datetime_kst import now_kst, to_utc_naive
from foms.services.orders.drawing_factory import factory_made, present_factories
from models import Notification, Order, ProductionRun

#: 띠를 보내는 한국 시각(시).
SLOT_HOURS: tuple[int, ...] = (9, 13)

#: 이 프로세스가 이미 끝낸 칸 ``{'day': 'YYYY-MM-DD', 'slots': {9, 13}}``. 날이 바뀌면 비운다.
_DONE: dict[str, Any] = {"day": "", "slots": set()}


def current_slot(now: datetime.datetime) -> Optional[int]:
    """지금 속한 칸(시). 9시 전이면 None, 13시 전이면 9, 그 뒤면 13."""
    passed = [hour for hour in SLOT_HOURS if now.hour >= hour]
    return passed[-1] if passed else None


def _done_slots(today: datetime.date) -> set[int]:
    if _DONE["day"] != today.isoformat():
        _DONE["day"], _DONE["slots"] = today.isoformat(), set()
    return _DONE["slots"]


def due_by_factory(db: Any, today: datetime.date) -> dict[int, list[str]]:
    """공장 → 오늘 나가는데 아직 안 끝난 주문의 고객 이름들(주문 번호 순).

    공정을 시작하기 전인 외주 시공 주문은 우리 공장에서 만들지 않으므로 뺀다. 시작한 주문은 그대로 센다.
    """
    day = today.isoformat()
    started = exists().where(ProductionRun.order_id == Order.id, ProductionRun.is_current.is_(True))
    found = (db.query(Order, started)
             .filter(Order.active_filter(), Order.is_erp_order.is_(True), Order.erp_stage_code.in_(_PRODUCTION_STAGE_CODES),
                     window_condition(day, day))
             .order_by(Order.id.asc()).all())
    due = [(order, bool(has_run)) for order, has_run in found
           if today in [ship_day for ship_day, _kind in order_ship_dates(order)]]
    maybe = [order for order, has_run in due if not has_run and has_workers(order.structured_data)]
    sep_map = stored_sep_map(db) if maybe else {}  # 시작 전이고 시공자 이름이 있는 주문이 있을 때만 출고 설정을 읽는다
    out: dict[int, list[str]] = {}
    for order, has_run in due:
        if not has_run and is_outsource_order(order, sep_map):
            continue
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        for factory in present_factories(sd) or (DEFAULT_FACTORY,):
            if not factory_made(sd, factory):
                out.setdefault(factory, []).append(_customer(order))
    return out


def run(db: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """알림 루프가 돌 때마다 불려, 보낼 칸이면 알람 줄을 세션에 만든다. 커밋은 부르는 쪽이 한다.

    돌려주는 ``{enabled, slot, orders, notifications, outbox}`` 의 ``outbox`` 는 커밋 뒤 :func:`deliver` 에 넘긴다(보낼 것이
    없으면 None).
    ``now`` 는 시간대가 있는 한국 시각이고, 시험이 넣는다.
    """
    result: dict[str, Any] = {"enabled": floor_alarm.enabled(), "slot": None, "orders": 0, "notifications": 0, "outbox": None}
    if not result["enabled"]:
        return result
    now = now or now_kst()
    today, slot = now.date(), current_slot(now)
    if slot is None or slot in _done_slots(today):
        return result
    result["slot"] = slot
    since = to_utc_naive(now.replace(hour=slot, minute=0, second=0, microsecond=0))
    already = (db.query(Notification.id)
               .filter(Notification.notification_type == T.NOTICE_DUE_TODAY, Notification.created_at >= since).first())
    if already is not None:  # 이미 커밋된 줄이 있으면 이 칸은 끝났다. 다른 WORKER 가 보냈어도 같다
        _done_slots(today).add(slot)
        return result
    due = due_by_factory(db, today)
    result["orders"] = sum(len(names) for names in due.values())
    reads = rules.Reads(db, to_utc_naive(now), today)
    alarms = []
    for lead in reads.leads() if due else []:
        names = due.get(account_production_factory(lead) or DEFAULT_FACTORY)
        if names:  # 받는 반장의 언어로 짓는다
            alarms.append(make_alarm(lead, int(lead.id), T.NOTICE_DUE_TODAY, partial(T.due_today, names)))
    if not alarms:  # 보낼 것이 없어도 이 칸은 한 번 본 것으로 끝낸다
        _done_slots(today).add(slot)
        return result
    outbox = floor_alarm.Outbox()
    floor_alarm.save(db, reads, floor_alarm_reads.Plan(alarms=alarms), outbox)
    result.update(notifications=len(alarms), outbox=outbox)
    return result


def deliver(db: Any, result: dict[str, Any]) -> None:
    """커밋한 뒤 받는 반장의 종 숫자와 실시간 띠를 보낸다. 폰 알림은 없다."""
    if result.get("outbox") is not None:
        floor_alarm.deliver(db, result["outbox"])
