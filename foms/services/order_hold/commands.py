"""보류하고, 더 기다리고, 푼다. 저장(commit)은 부르는 쪽이 한다."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any, NamedTuple, Optional

from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.core.order_doc import editing, execute_order_mutation, lock_order_row, read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.access import is_owned_by_partner
from foms.services.order_hold.badge import match_badge
from foms.services.order_hold.dates import can_set_date, clear_order_date, set_item_dates, set_order_date
from foms.services.order_hold.items import held_lines, names_of, pick_lines, set_held_lines
from foms.services.order_hold.owners import owner_to_save
from foms.services.order_hold.reasons import can_hold, stage_of
from foms.services.order_hold.schemas import (
    CHANGED_EVENT,
    ITEMS_RELEASED_EVENT,
    RELEASED_EVENT,
    HoldAsk,
    HoldChanged,
    HoldInputError,
    HoldRefused,
    ReleaseAsk,
    WaitAsk,
)
from foms.services.order_hold.scope import ALL, NONE, ON_HOLD, SOME, hold_scope, read_hold_doc, status_text
from foms.services.orders.construction_schedule import ScheduleWrite
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.orders.item_construction_done import ItemLine, item_lines, order_construction_dates
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.state_axes import read_hold
from models import Order, OrderEvent, User


class Actor(NamedTuple):
    """누른 사람과, 협력사 직원인지."""

    user: User
    is_partner: bool

    @property
    def memo_key(self) -> str:
        """메모를 적는 칸. 협력사와 직원의 칸이 달라, 서로의 메모를 덮거나 협력사에 직원 메모를 보내지 않는다."""
        return "partner_memo" if self.is_partner else "memo"


def _lock(db: Any, order_id: int, version: int, is_held: bool) -> Order:
    """주문을 잠그고, 창을 연 뒤에 바뀌지 않았는지 본다."""
    order = lock_order_row(db, order_id)
    if order is None or order.mutation_version != version or (hold_scope(order.structured_data, order.status) != NONE) != is_held:
        raise HoldChanged
    return order


def _check_partner_owns(order: Order, actor: Actor) -> None:
    if actor.is_partner and not is_owned_by_partner(order.structured_data, order.partner_org_id):
        raise HoldRefused("본사에서 확인하는 보류입니다. 본사에 말씀해 주세요.")


def _hash(*parts: Any) -> str:
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def _transition(db: Any, order: Order, actor: Actor, command: str, reason: Optional[str] = None) -> OrderEvent:
    """전이 엔진으로 보류를 걸거나 풀고, 엔진이 남긴 이력을 돌려준다."""
    is_holding = command == "HOLD_ORDER"
    result = transition_order(
        db, command_id=command, order_id=order.id, actor_user_id=actor.user.id,
        expected_from="NONE" if is_holding else "HELD", target_value="HELD" if is_holding else "NONE",
        scope_hash=_hash(command, order.id), request_hash=_hash(command, reason), expected_version=order.mutation_version,
        reason=reason)
    return db.get(OrderEvent, result.event_id)


def _change(db: Any, order: Order, actor: Actor, event_type: str, write: Callable[[], None]) -> OrderEvent:
    """전이가 아닌 보류 바꾸기. 주문 버전을 올리고 이력 한 줄을 남긴다."""
    event = OrderEvent(order_id=order.id, event_type=event_type, payload={}, created_by_user_id=actor.user.id,
                       created_at=now_utc_naive())

    def mutate(session: Any, _orders: list[Order]) -> dict[int, list[str]]:
        write()
        session.add(event)
        return {order.id: ["ORDERS_INDEX", f"ORDER_DETAIL:{order.id}"]}

    execute_order_mutation(
        db, actor_user_id=actor.user.id, policy_id=event_type, order_ids=[order.id],
        expected_versions={order.id: order.mutation_version}, scope_hash=_hash(event_type, order.id),
        request_hash=_hash(event_type), mutation=mutate)
    return event


def _settle_status(order: Order, before: Any) -> None:
    """보류 범위에 맞게 ``order.status`` 를 다시 정한다. 전체 보류만 ``ON_HOLD`` 다.

    ``before`` 는 보류하기 전의 글이다. 그것도 없고 단계도 모르는 옛 주문은 주문접수로 돌린다.
    """
    if hold_scope(order.structured_data) == ALL:
        order.status = ON_HOLD
        return
    order.status = before
    reproject_legacy_status(order)
    if order.status != ON_HOLD:
        return
    with editing(order) as doc:
        doc.setdefault("workflow", {})["stage"] = "RECEIVED"
    sync_erp_flat_columns(order, order.structured_data)
    order.status = "RECEIVED"


def _record(order: Order, actor: Actor, event: OrderEvent, note: str, **facts: Any) -> None:
    """이력과 감사에 같은 내용을 남긴다. 메모는 협력사에 보이면 안 되므로 남기지 않는다."""
    kept = {key: value for key, value in facts.items() if value not in (None, "", [])}
    kept["by_side"] = "partner" if actor.is_partner else "staff"
    event.payload = {**event.payload, **kept}
    message, user_id, fields = build_order_action_audit(order, event.event_type, actor.user.id, note=note or None, extra=kept)
    log_access(message, user_id, **fields)


def _some_names(doc: dict[str, Any], lines: list[ItemLine]) -> list[str]:
    """일부 보류면 멈춘 제품 이름, 전체면 빈 목록."""
    return names_of(lines) if hold_scope(doc) == SOME else []


def put_on_hold(db: Any, order_id: int, actor: Actor, ask: HoldAsk) -> list[ScheduleWrite]:
    """주문이나 고른 제품을 보류한다. 저장한 뒤 알릴 시공일 바뀜을 돌려준다.

    Raises:
        HoldChanged: 창을 연 뒤에 주문이 바뀌었거나 이미 보류했다.
        HoldRefused: 보류할 수 없는 단계다.
        HoldInputError: 고를 수 없는 제품이나 담당이다.
    """
    order = _lock(db, order_id, ask.version, is_held=False)
    if not can_hold(order, actor.is_partner):
        raise HoldRefused("완료한 주문은 보류할 수 없습니다.")
    sd = read_doc(order.structured_data)
    lines, owner = pick_lines(item_lines(sd), ask.items), owner_to_save(db, order, actor.is_partner, ask.owner)
    if owner is None:
        raise HoldInputError("고를 수 없는 확인 담당입니다. 다시 골라 주세요.")
    if ask.clears_date and len(lines) < len(item_lines(sd)):
        raise HoldInputError("제품을 일부만 보류할 때는 시공일을 미정으로 바꿀 수 없습니다.")
    stage, before, was = stage_of(order), order.status, ", ".join(order_construction_dates(sd)) if ask.clears_date else ""
    event = _transition(db, order, actor, "HOLD_ORDER", ask.reason)
    with editing(order) as doc:
        hold = doc["workflow"]["hold"]
        hold.update(owner=owner, check_date=ask.check_date, stage=stage, by_side="partner" if actor.is_partner else "staff",
                    status_before=before)
        hold.update({key: value for key, value in ((actor.memo_key, ask.memo), ("was_construction_date", was)) if value})
        set_held_lines(doc, hold, lines)
        match_badge(doc, actor.user.name)
    _settle_status(order, before)
    _record(order, actor, event, ask.reason, stage=stage, items=_some_names(doc, lines), owner=owner, check_date=ask.check_date,
            was_construction_date=was)
    return [clear_order_date(db, order, actor.user)] if ask.clears_date else []


def keep_waiting(db: Any, order_id: int, actor: Actor, ask: WaitAsk) -> None:
    """다시 확인할 날을 미루고, 멈출 제품을 바꾼다.

    Raises:
        HoldChanged: 창을 연 뒤에 주문이 바뀌었거나 이미 풀었다.
        HoldRefused: 협력사가 본사 보류를 바꾸려 했다.
        HoldInputError: 고를 수 없는 제품이다.
    """
    order = _lock(db, order_id, ask.version, is_held=True)
    _check_partner_owns(order, actor)
    sd, before = read_doc(order.structured_data), status_text(order)
    lines = held_lines(sd, order.status) if ask.items is None else pick_lines(item_lines(sd), ask.items)

    def write() -> None:
        with editing(order) as doc:
            workflow = doc.setdefault("workflow", {})
            hold = workflow["hold"] = {"reason": None, "stage": stage_of(order), **read_hold_doc(doc), "active": True,
                                       "check_date": ask.check_date, "status_before": before}
            if ask.memo is not None:
                hold[actor.memo_key] = ask.memo
            if ask.items is not None:
                set_held_lines(doc, hold, lines)
            match_badge(doc, actor.user.name)
        _settle_status(order, before)

    event = _change(db, order, actor, CHANGED_EVENT, write)
    _record(order, actor, event, f"{ask.check_date} 다시 확인", check_date=ask.check_date,
            items=_some_names(read_doc(order.structured_data), lines))


def release(db: Any, order_id: int, actor: Actor, ask: ReleaseAsk) -> list[ScheduleWrite]:
    """보류를 모두 풀거나 고른 제품만 푼다. 저장한 뒤 알릴 시공일 바뀜을 돌려준다.

    직원이 정한 날짜는 시공일로 쓰고, 협력사가 적은 희망 시공일은 이력에만 남긴다.

    Raises:
        HoldChanged: 창을 연 뒤에 주문이 바뀌었거나 이미 풀었다.
        HoldRefused: 협력사가 본사 보류를 풀려고 했다.
        HoldInputError: 고를 수 없는 제품이나 날짜다.
    """
    order = _lock(db, order_id, ask.version, is_held=True)
    _check_partner_owns(order, actor)
    sd, was_whole = read_doc(order.structured_data), hold_scope(order.structured_data, order.status) == ALL
    held = held_lines(sd, order.status)
    freed = pick_lines(held, ask.items)
    left = [line for line in held if line not in freed]
    if left:
        event = _change(db, order, actor, ITEMS_RELEASED_EVENT, lambda: _keep_only(order, actor, left))
    else:
        event = _release_all(db, order, actor)
    is_whole, written = was_whole and not left, None
    if ask.date is not None and not actor.is_partner:
        if not can_set_date(order):
            raise HoldInputError("이 단계에서는 시공일을 바꾸지 않습니다.")
        written = (set_order_date(db, order, actor.user, ask.date) if is_whole
                   else set_item_dates(db, order, actor.user, freed, ask.date))
    names = [] if is_whole else names_of(freed)
    _record(order, actor, event, ", ".join(names), items=names, items_left=names_of(left),
            construction_date=written.date if written else None, wish_date=ask.date if actor.is_partner else None)
    return [written] if written else []


def _keep_only(order: Order, actor: Actor, left: list[ItemLine]) -> None:
    """``left`` 만 멈춘 채로 둔다. 주문 전체 보류에서 제품 하나만 풀면 나머지는 일부 보류가 된다."""
    before = status_text(order)
    with editing(order) as doc:
        workflow = doc.setdefault("workflow", {})
        hold = workflow["hold"] = {"reason": None, "stage": stage_of(order), **read_hold_doc(doc), "active": True}
        set_held_lines(doc, hold, left)
        match_badge(doc, actor.user.name)
    _settle_status(order, before)


def _release_all(db: Any, order: Order, actor: Actor) -> OrderEvent:
    """보류를 끝낸다. 상태 글만 보류로 남은 옛 주문은 엔진이 보류로 보지 않으므로 글만 바로잡는다."""
    if read_hold(order) == "HELD":
        event = _transition(db, order, actor, "RELEASE_HOLD")
    else:
        event = _change(db, order, actor, RELEASED_EVENT, lambda: None)
    with editing(order) as doc:
        match_badge(doc, actor.user.name)
    _settle_status(order, order.status)
    return event


__all__ = ["Actor", "keep_waiting", "put_on_hold", "release"]
