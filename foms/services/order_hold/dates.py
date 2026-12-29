"""보류하거나 풀 때 시공일을 바꾼다."""

from __future__ import annotations

import copy
import hashlib
import uuid
from collections.abc import Sequence
from typing import Any, Optional

from foms.core.auth import log_access
from foms.core.clock import get_today_kst, now_utc_naive
from foms.core.order_doc import editing, execute_order_mutation, read_doc
from foms.services.audit_message_display import describe_field_change
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.notifications.drawing_order_change import apply_drawing_order_change_alert
from foms.services.notifications.production_change import apply_production_change_alert
from foms.services.order_hold.access import staff_can_change
from foms.services.order_hold.reasons import AS_STAGE, stage_of
from foms.services.order_hold.schemas import HoldInputError
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.construction_schedule import (
    ScheduleWrite,
    first_order_date,
    validate_schedule_input,
    write_construction_schedule,
)
from foms.services.orders.item_construction_done import ItemLine, is_split_order, order_construction_dates
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.structured_diff import diff_structured
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order, User


def why_not_clear(order: Order) -> str:
    """보류하면서 시공일을 미정으로 바꿀 수 없는 까닭. 바꿀 수 있으면 빈 글이다. 화면에 그대로 보인다."""
    sd = read_doc(order.structured_data)
    if is_split_order(sd):
        return "제품마다 시공일이 달라 한꺼번에 미정으로 바꿀 수 없습니다."
    days = order_construction_dates(sd)
    if not days:
        return "아직 시공일을 정하지 않은 주문입니다."
    if stage_of(order) == AS_STAGE:
        return "AS를 처리하는 동안에는 시공일을 바꾸지 않습니다."
    return "" if days[-1] >= get_today_kst().isoformat() else "시공일이 이미 지났습니다."


#: 공장의 반장에게 보일 글.
DATE_BY_OFFICE = "시공일은 사무실에서 바꿉니다."


def may_move_date(user: Any, is_partner: bool) -> bool:
    """시공일 칸을 쓸 수 있는 사람인지. 협력사는 그 칸에 희망 시공일을 적고, 공장의 반장은 보류만 걸고 푼다."""
    return is_partner or staff_can_change(user)


def can_set_date(order: Order) -> bool:
    """보류를 풀면서 시공일을 정할 수 있는지. 시공을 마친 단계에서는 정하지 않는다."""
    return stage_of(order) not in (None, "CS", AS_STAGE)


def _order_time(order: Order) -> str:
    schedule = read_doc(order.structured_data).get("schedule") or {}
    return str((schedule.get("construction") or {}).get("time") or "")


def _write_order_date(db: Any, order: Order, user: User, day: str) -> ScheduleWrite:
    from_date = first_order_date(read_doc(order.structured_data)) if day else None
    written = write_construction_schedule(db, order, user, date=day, time=_order_time(order), from_date=from_date)
    context = order_audit_context(order)
    message = describe_field_change(order_id=order.id, field="scheduled_date", before=written.before_date,
                                    after=written.date, has_before=True, **context)
    log_access(message, user.id, auto_commit=False, action="ORDER_FIELD_UPDATED", target_type="order", target_id=order.id,
               detail={"field": "scheduled_date", "before": written.before_date, "after": written.date,
                       "source": "order_hold", "change_set": written.change_set_id, **context})
    return written


def clear_order_date(db: Any, order: Order, user: User) -> ScheduleWrite:
    """주문의 시공일을 미정으로 바꾼다. 저장(commit)과 알림은 부르는 쪽이 한다.

    Raises:
        HoldInputError: 이 주문은 미정으로 바꿀 수 없다.
    """
    if reason := why_not_clear(order):
        raise HoldInputError(reason)
    return _write_order_date(db, order, user, "")


def set_order_date(db: Any, order: Order, user: User, day: str) -> Optional[ScheduleWrite]:
    """보류를 푼 주문의 시공일을 정한다. 지금 날짜와 같으면 아무것도 하지 않는다.

    Raises:
        HoldInputError: 지난 날짜이거나, 제품마다 시공일이 다른 주문의 날짜를 비우려 했다.
        ScheduleInputError: 시공일로 쓸 수 없는 날짜다.
    """
    sd = read_doc(order.structured_data)
    if day == first_order_date(sd):
        return None
    if day:
        validate_schedule_input(day, "")
    elif is_split_order(sd):
        raise HoldInputError("제품마다 시공일이 다른 주문입니다. 시공일을 골라 주세요.")
    return _write_order_date(db, order, user, day)


def set_item_dates(db: Any, order: Order, user: User, lines: Sequence[ItemLine], day: str) -> Optional[ScheduleWrite]:
    """보류를 푼 제품의 시공일만 정한다. 주문의 시공일과 다른 제품의 시공일은 그대로다. 날짜가 모두 같으면 아무것도 하지 않는다.

    지금 있는 일정 저장은 주문의 시공일을 옮기는 일만 하므로, 같은 알림과 변경 기록을 써서 제품 칸에 적는다.

    Raises:
        HoldInputError: 있던 시공일을 비우려 했다. 비우면 주문의 시공일을 물려받아 미정이 되지 않는다.
        ScheduleInputError: 시공일로 쓸 수 없는 날짜다.
    """
    moving = [line for line in lines if (day not in line.dates if day else line.dates)]
    if not moving:
        return None
    if not day:
        raise HoldInputError("제품 하나만 미정으로 바꿀 수는 없습니다. 시공일을 골라 주세요.")
    validate_schedule_input(day, "")
    before = copy.deepcopy(read_doc(order.structured_data))
    notices: list[tuple[str, Any, bool]] = []

    def write(_session: Any, _orders: list[Order]) -> dict[int, list[str]]:
        with editing(order) as doc:
            for line in moving:
                doc["items"][line.index]["construction_date"] = day
            notices.extend(_tell_teams(db, order, before, doc, user, moving, day))
        sync_erp_flat_columns(order, order.structured_data)
        order.structured_updated_at = now_utc_naive()
        return {order.id: ["ORDERS_INDEX", f"ORDER_DETAIL:{order.id}"]}

    request = hashlib.sha256(repr((order.id, [line.index for line in moving], day)).encode()).hexdigest()
    execute_order_mutation(
        db, actor_user_id=user.id, policy_id="ORDER_HOLD_ITEM_DATES", order_ids=[order.id],
        expected_versions={order.id: order.mutation_version}, scope_hash=request, request_hash=request, mutation=write)
    changes = diff_structured(before, order.structured_data, max_changes=-1).changes
    change_set = str(uuid.uuid4())
    count = record_field_changes(db, changes, order_id=order.id, actor_user_id=user.id, change_set_id=change_set)
    return ScheduleWrite(before_date=", ".join(moving[0].dates), before_time="", date=day, time="", change_set_id=change_set,
                         change_count=count, reason_required=False, notifications=notices)


def _tell_teams(db: Any, order: Order, before: dict[str, Any], doc: dict[str, Any], user: User, moving: Sequence[ItemLine],
                day: str) -> list[tuple[str, Any, bool]]:
    """도면팀과 생산팀에 바뀐 시공일을 알릴 준비를 한다. 보내는 것은 저장한 뒤다."""
    who = {"actor_user_id": user.id, "actor_name": user.name}
    drawing = apply_drawing_order_change_alert(
        db, order, before, doc, old_notes=order.notes, new_notes=order.notes,
        old_is_regional=order.is_regional, new_is_regional=order.is_regional,
        old_construction_type=order.construction_type, new_construction_type=order.construction_type, **who)
    old_day = moving[0].dates[0] if moving[0].dates else None
    text = f"{', '.join(line.name for line in moving)} {_dates_to_md(old_day)} → {_dates_to_md(day)}"
    production = apply_production_change_alert(db, order, "construction_date", text, date_from=old_day, date_to=day, **who)
    return [("drawing", *drawing), ("production", *production)]
