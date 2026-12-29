"""보류하거나 푼 것을 저장한 뒤에 알린다. 알림이 실패해도 보류는 이미 저장돼 있다."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from typing import Any

from sqlalchemy import inspect

from foms.core.notify import (
    emit_erp_notification_to_users,
    enqueue_push_for_notification,
    invalidate_badge_cache_for_user_ids,
    resolve_notification_recipient_user_ids,
)
from foms.core.order_doc import read_doc
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.error_logging import log_handled_exception
from foms.services.order_hold.notice_rows import add_rows, new_row
from foms.services.order_hold.notice_text import Words, changed_words, wish_words
from foms.services.order_hold.reasons import SHIPMENT, stage_of, stage_team
from foms.services.order_hold.schemas import HELD_EVENT
from foms.services.order_hold.scope import held_uids
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.item_construction_done import item_lines, order_construction_dates
from foms.services.production import floor_alarm, floor_alarm_text
from models import Notification, NotificationUserState, Order, OrderEvent, PartnerOrg, User

PRODUCTION = "PRODUCTION"
_ALARMS = (floor_alarm_text.STOP_HOLD, floor_alarm_text.NOTICE_HOLD_RELEASED)


def tell(db: Any, events: Sequence[OrderEvent]) -> None:
    """이 요청에서 저장된 보류와 풀림을 알린다. 저장하지 않았거나 되돌린 것은 알리지 않는다."""
    saved = [inspect(event).identity for event in events]
    db.rollback()  # 저장하지 않고 남은 것을 지워야, 아래에서 읽히는 이력이 정말 저장된 것이다
    for identity in saved:
        try:
            event = db.get(OrderEvent, identity[0]) if identity else None
            if event is not None:
                _tell_one(db, event)
        except Exception:  # noqa: BLE001 — 알림을 못 보냈다고 이미 끝난 보류를 실패로 답하지 않는다
            db.rollback()
            log_handled_exception("order hold notice")


def _tell_one(db: Any, event: OrderEvent) -> None:
    order, actor = db.get(Order, event.order_id), db.get(User, event.created_by_user_id)
    stage = event.payload.get("stage") or stage_of(order)
    told = _tell_factory(db, order, event, actor) if stage == PRODUCTION else set()
    if not _tells_team(event, actor):
        return
    rows = _rows(db, order, event, actor, stage_team(order, stage), told)
    people = add_rows(db, rows, actor.id)
    db.commit()
    _deliver(db, rows, people)


def _tells_team(event: OrderEvent, actor: User) -> bool:
    """그 단계를 맡은 팀에 알릴지. 직원이 한 일은 보류 풀기 창에서 푼 것만 알린다. 그 창에 알린다고 적혀 있다."""
    if actor.role == "PARTNER" or is_list_freelancer(actor):
        return True
    return event.event_type != HELD_EVENT and not event.payload.get("next_stage")


def _tell_factory(db: Any, order: Order, event: OrderEvent, actor: User) -> set[int]:
    """생산 현장 알람을 울리고, 받은 사람 번호를 돌려준다.

    공장 화면에서 보류하거나 제작을 끝내며 보류를 푼 주소는 스스로 알람을 울린다. 그런 요청이면 다시 울리지 않는다.
    """
    told = _alarmed(db, order.id, event.created_at)
    if told:
        return told
    since, is_held = event.created_at, event.event_type == HELD_EVENT
    floor_alarm.note(db, "hold" if is_held else "hold_released", order.id, actor, **_alarm_facts(order, event.payload, is_held))
    floor_alarm.flush(db)
    return _alarmed(db, order.id, since)


def _alarmed(db: Any, order_id: int, since: datetime.datetime) -> set[int]:
    """``since`` 뒤로 이 주문의 보류 알람을 받은 사람."""
    rows = db.query(NotificationUserState.user_id).join(
        Notification, Notification.id == NotificationUserState.notification_id).filter(
        Notification.order_id == order_id, Notification.notification_type.in_(_ALARMS), Notification.created_at >= since)
    return {user_id for (user_id,) in rows}


def _alarm_facts(order: Order, facts: dict[str, Any], is_held: bool) -> dict[str, Any]:
    """현장 알람에 실을 내용. 제품 몇 개만 보류하거나 풀었으면 그 제품 이름과 도면을 싣는다."""
    items, sd = facts.get("items") or [], read_doc(order.structured_data)
    if not items:
        return {"reason": facts.get("reason") or ""}
    held = set(held_uids(sd))
    freed = {line.uid for line in item_lines(sd) if line.name in items} - held
    shown = {"reason": facts.get("reason") or "", "items": items}
    if not resolve_final_drawing_files(sd):
        return shown
    return {**shown, "drawing_keys": _drawings_of(sd, held if is_held else freed), "left_keys": [] if is_held else _drawings_of(sd, held)}


def _drawings_of(sd: dict[str, Any], uids: set[Any]) -> list[str]:
    """그 제품들의 도면. 어느 제품의 도면인지 모르는 것도 넣는다."""
    linked = {entry["key"]: file_item_uids(sd, entry) for entry in resolve_final_drawing_files(sd)}
    return [key for key, items in linked.items() if not items or uids & set(items)]


def _rows(db: Any, order: Order, event: OrderEvent, actor: User, team: str, told: set[int]) -> list[Notification]:
    """보류하거나 푼 것을 우리 팀에 알릴 줄. 현장 알람을 이미 받은 사람은 뺀다."""
    who = f"{db.get(PartnerOrg, actor.partner_org_id).name}에서" if actor.role == "PARTNER" else f"{actor.name} 님이"
    wish, rows = event.payload.get("wish_date"), []
    if wish:
        dates = order_construction_dates(read_doc(order.structured_data))
        rows.append(new_row(order, wish_words(order, wish, dates[0] if dates else "", who), actor, target_team=SHIPMENT))
    if wish and team == SHIPMENT:
        return rows  # 희망 시공일 알림에 보류를 풀었다는 말이 있다
    return rows + _team_rows(db, order, changed_words(order, event, who), actor, team, told)


def _team_rows(db: Any, order: Order, words: Words, actor: User, team: str, told: set[int]) -> list[Notification]:
    if not told:
        return [new_row(order, words, actor, target_team=team)]
    people = resolve_notification_recipient_user_ids(db, target_team=team, include_admin=False) - told
    return [new_row(order, words, actor, target_type="USER", target_user_id=user_id) for user_id in sorted(people)]


def _deliver(db: Any, rows: list[Notification], people: dict[int, list[int]]) -> None:
    """종 숫자를 새로 세게 하고, 켜 둔 화면과 폰에 보낸다. 하나를 못 보내도 나머지는 보낸다."""
    for row in rows:
        try:
            invalidate_badge_cache_for_user_ids(people[row.id])
            emit_erp_notification_to_users(people[row.id], {
                "notification_id": row.id, "order_id": row.order_id, "notification_type": row.notification_type,
                "title": row.title, "message": row.message})
            enqueue_push_for_notification(row.id, db=db)
        except Exception:  # noqa: BLE001 — 알림 줄은 이미 저장돼 종 목록에는 보인다
            log_handled_exception("order hold notice delivery")
