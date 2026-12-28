"""주문에 있었던 일과 바뀐 칸을 화면에 보낼 모양으로 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.order_changes.queries.history import (
    changes_in_sets,
    find_order,
    find_user,
    recent_change_set_ids,
    recent_order_events,
    user_cards,
    user_names,
)
from foms.areas.order_changes.service.event_words import translate_event_type_to_korean
from foms.areas.order_changes.service.field_restore import describe_restorability
from foms.areas.order_changes.service.reasons import reasons_for_change_sets
from foms.services.audit_message_display import describe_change, is_first_fill_row, path_label, resolve_mirror_rows
from foms.services.datetime_kst import format_datetime_kst
from models import Order, OrderFieldChange, User

Answer = tuple[dict[str, Any], int]

#: 한 번에 돌려줄 저장 묶음의 수. 오래된 주문은 저장이 수백 번이라 끝을 둔다.
_FIELD_CHANGE_SET_LIMIT = 50

#: 저장 묶음 하나에 담을 바뀐 칸의 수. 한꺼번에 많이 저장해도 답이 너무 커지지 않게 한다.
_FIELD_CHANGE_ROW_LIMIT = 200


def find_order_and_user(
    db: Any, order_id: int, user_id: Optional[int],
) -> tuple[Optional[Order], Optional[User], Optional[Answer]]:
    """주문과 직원을 찾는다. 하나라도 없으면 셋째 자리에 거절하는 답을 담는다."""
    order = find_order(db, order_id)
    if not order:
        return None, None, ({'success': False, 'error': '주문을 찾을 수 없습니다.'}, 404)
    user = find_user(db, user_id)
    if not user:
        return order, None, ({'success': False, 'error': '사용자를 찾을 수 없습니다.'}, 401)
    return order, user, None


def list_order_events(db: Any, order_id: int, event_types: list[str], limit: int) -> list[dict[str, Any]]:
    """주문에 있었던 일을 최근 것부터, 화면에 쓸 이름과 한 사람의 이름을 붙여 돌려준다."""
    rows = recent_order_events(db, order_id, event_types, limit)
    names = user_names(db, {row.created_by_user_id for row in rows if row.created_by_user_id})
    return [{
        'id': row.id,
        'order_id': row.order_id,
        'event_type': row.event_type,
        'event_label': translate_event_type_to_korean(row.event_type),
        'payload': row.payload,
        'created_by_user_id': row.created_by_user_id,
        'created_by_name': names.get(row.created_by_user_id),
        'created_at': format_datetime_kst(row.created_at) if row.created_at else None,
    } for row in rows]


def read_field_changes(db: Any, order_id: int, user_id: Optional[int]) -> Answer:
    """주문에서 바뀐 칸을 저장 묶음마다 모아 최근 것부터 돌려준다.

    관리자는 모두 보고, 다른 직원은 자기가 바꾼 것만 본다. ``truncated`` 가 참이면 더 오래된
    내역이 남아 있을 수 있다는 뜻이다.
    """
    order, user, refusal = find_order_and_user(db, order_id, user_id)
    if refusal:
        return refusal

    set_ids = _latest_sets(db, order_id, None if user.role == 'ADMIN' else user.id)
    if not set_ids:
        return {'success': True, 'data': {'change_sets': [], 'truncated': False}}, 200

    rows = changes_in_sets(db, order_id, set_ids)
    # 되돌릴 수 있는지는 지금 값과 견줘야 안다
    current_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    actors = user_cards(db, {row.actor_user_id for row in rows if row.actor_user_id})
    grouped = _group_by_set(rows, actors, current_sd)

    reasons = reasons_for_change_sets(db, grouped.keys())
    for set_id, bucket in grouped.items():
        bucket['reason'] = reasons.get(set_id)
    return {'success': True, 'data': {
        'change_sets': [grouped[set_id] for set_id in set_ids if set_id in grouped],
        'truncated': len(set_ids) >= _FIELD_CHANGE_SET_LIMIT,
    }}, 200


def _latest_sets(db: Any, order_id: int, actor_user_id: Optional[int]) -> list[str]:
    """최근 저장 묶음의 번호를 겹치지 않게, 정한 수만큼만 고른다."""
    found = recent_change_set_ids(
        db, order_id, actor_user_id, _FIELD_CHANGE_SET_LIMIT * _FIELD_CHANGE_ROW_LIMIT)
    return list(dict.fromkeys(found))[:_FIELD_CHANGE_SET_LIMIT]


def _group_by_set(
    rows: list[OrderFieldChange], actors: dict[int, dict[str, Any]], current_sd: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """바뀐 칸을 저장 묶음마다 담는다. 정한 수를 넘은 칸은 담지 않고 몇 개인지만 센다."""
    hidden, mirror_labels = _mirror_rows(rows)
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.id in hidden:
            continue
        bucket = grouped.setdefault(row.change_set_id, {
            'change_set': row.change_set_id,
            'at': format_datetime_kst(row.created_at) if row.created_at else None,
            'actor': actors.get(row.actor_user_id),
            'changes': [],
            'truncated': 0,
        })
        if len(bucket['changes']) >= _FIELD_CHANGE_ROW_LIMIT:
            bucket['truncated'] += 1
            continue
        bucket['changes'].append(_change_entry(row, mirror_labels.get(row.id), current_sd))
    return grouped


def _mirror_rows(rows: list[OrderFieldChange]) -> tuple[set[int], dict[int, str]]:
    """직접 적은 금액과 거기서 계산된 금액이 같으면 화면에는 한 줄만 낸다. 숨길 줄과 남는 줄의 이름을 준다."""
    by_set: dict[str, list[OrderFieldChange]] = {}
    for row in rows:
        by_set.setdefault(row.change_set_id, []).append(row)
    hidden: set[int] = set()
    labels: dict[int, str] = {}
    for set_rows in by_set.values():
        set_hidden, set_labels = resolve_mirror_rows([
            {'id': row.id, 'path': row.path, 'before': row.before_value, 'after': row.after_value}
            for row in set_rows
        ])
        hidden |= set_hidden
        labels.update(set_labels)
    return hidden, labels


def _change_entry(row: OrderFieldChange, mirror_label: Optional[str], current_sd: dict[str, Any]) -> dict[str, Any]:
    """바뀐 칸 하나를 화면에 보일 글로 만들고, 되돌릴 수 있는지와 그 까닭을 붙인다."""
    change = {
        'path': row.path,
        'before': row.before_value,
        'after': row.after_value,
        'op': row.op,
        'item': row.item_name,
    }
    return {
        'id': row.id,
        'label': mirror_label or path_label(row.path),
        'text': describe_change(change, label_override=mirror_label),
        'item': row.item_name,
        # 빈칸에 처음 적은 값은 화면이 접어 둔다
        'first_fill': is_first_fill_row(row.op, row.before_value),
        **describe_restorability(row, current_sd),
    }
