"""한 주문의 바뀜과 내가 한 바뀜을 화면에 보낼 모양으로 만든다."""

from __future__ import annotations

from typing import Any, Callable, Optional

from foms.areas.order_changes.queries.history import (
    find_order,
    find_user,
    latest_events_by_user,
    latest_events_of_order,
    orders_by_ids,
    users_by_ids,
)
from foms.areas.order_changes.service.display_name import get_order_display_name
from foms.areas.order_changes.service.event_description import generate_change_description
from foms.areas.order_changes.service.event_words import (
    translate_event_type_to_korean,
    translate_reason_to_korean,
    translate_target_to_korean,
    translate_value_to_korean,
)
from foms.areas.order_changes.service.field_history import Answer
from foms.services.datetime_kst import format_datetime_kst
from models import OrderEvent

_NO_USER = {'success': False, 'message': '사용자를 찾을 수 없습니다.'}


def list_order_changes(
    db: Any, order_id: int, user_id: Optional[int], read_limit: Callable[[], Any],
) -> Answer:
    """한 주문의 바뀜을 최근 것부터 돌려준다. 관리자는 모두 보고, 다른 직원은 자기가 한 것만 본다.

    몇 개를 볼지는 직원을 찾은 뒤에 읽는다. 숫자가 아니면 ValueError 가 난다.
    """
    user = find_user(db, user_id)
    if not user:
        return dict(_NO_USER), 401

    limit = max(1, min(int(read_limit()), 500))
    rows = latest_events_of_order(db, order_id, None if user.role == 'ADMIN' else user_id, limit)
    people = {
        person.id: {'name': person.name, 'team': person.team}
        for person in users_by_ids(db, {row.created_by_user_id for row in rows if row.created_by_user_id})
    }
    order = find_order(db, order_id)
    customer_name = get_order_display_name(order) if order else f'주문 #{order_id}'

    events = [_order_change(row, people) for row in rows]
    return {
        'success': True,
        'events': events,
        'total': len(events),
        'customer_name': customer_name,
        'order_id': order_id
    }, 200


def list_my_changes(db: Any, user_id: Optional[int], read_limit: Callable[[], Any]) -> Answer:
    """내가 여러 주문에서 한 바뀜을 최근 것부터 돌려준다. 몇 개를 볼지는 직원을 찾은 뒤에 읽는다."""
    user = find_user(db, user_id)
    if not user:
        return dict(_NO_USER), 401

    limit = max(1, min(int(read_limit()), 1000))
    rows = latest_events_by_user(db, user_id, limit)
    customers = {
        order.id: get_order_display_name(order)
        for order in orders_by_ids(db, {row.order_id for row in rows if row.order_id})
    }
    events = [{
        'id': row.id,
        'order_id': row.order_id,
        'customer_name': customers.get(row.order_id, f'주문 #{row.order_id}'),
        'when': _when(row),
        **_what_changed(row),
        'event_type': row.event_type,
    } for row in rows]
    return {'success': True, 'events': events, 'total': len(events)}, 200


def _order_change(row: OrderEvent, people: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """바뀜 하나에 누가 했는지와 적어 둔 내용을 붙인다."""
    payload = row.payload or {}
    who = people.get(row.created_by_user_id, {'name': 'Unknown', 'team': ''})
    return {
        'id': row.id,
        'when': _when(row),
        'who_name': who['name'],
        'who_team': who['team'],
        **_what_changed(row),
        'override_reason': payload.get('override_reason'),
        'event_type': row.event_type,
        'payload': payload,
    }


def _when(row: OrderEvent) -> str:
    """언제 바뀌었는지 한국 시각으로 적는다."""
    return format_datetime_kst(row.created_at) if row.created_at else ''


def _what_changed(row: OrderEvent) -> dict[str, Any]:
    """무엇이 어떻게 왜 바뀌었는지를 한글로 적는다."""
    payload = row.payload or {}
    label = translate_event_type_to_korean(row.event_type)
    target = payload.get('target', '')
    reason = translate_reason_to_korean(payload.get('reason', ''), row.event_type, payload)
    return {
        'what_label': label,
        'how_text': generate_change_description(
            row.event_type,
            translate_target_to_korean(target),
            translate_value_to_korean(target, payload.get('before', '')),
            translate_value_to_korean(target, payload.get('after', '')),
            payload,
        ),
        'reason': reason,
        'is_override': payload.get('is_override', False),
    }
