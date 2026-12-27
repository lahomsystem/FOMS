"""실측 현황에서 담당 · 연락처 · 주소 한 칸을 고쳐 저장한다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action, field_label
from foms.services.erp_display import clean_dict_like_name
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_geocode import reset_order_geocode_on_address_change
from foms.services.order_geocode_outbox import enqueue_order_address_geocode
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.manager_names import normalize_manager_party, normalize_name_list
from foms.services.orders.revision import execute_order_mutation
from models import Order, OrderEvent

#: 고칠 수 있는 칸. 다른 칸은 받지 않는다.
MEASUREMENT_UPDATE_FIELDS = frozenset({'manager', 'address', 'phone'})
MEASUREMENT_FIELD_EVENT = 'MEASUREMENT_FIELD_UPDATED'
MEASUREMENT_POLICY_ID = 'ERP_EDIT'


@dataclass(frozen=True)
class FieldEdit:
    """칸 하나를 고치는 부탁.

    Attributes:
        expected_versions: 고치는 사람이 보고 있던 주문의 판 번호. 그사이 바뀌었으면 저장하지 않는다.
        idempotency_key: 같은 부탁이 두 번 와도 한 번만 저장하게 하는 열쇠.
    """

    order_id: int
    field: str
    value: str
    user_id: int | None
    expected_versions: dict[int, int] | None
    idempotency_key: str | None


def read_value(field: str, raw_value: Any) -> str:
    """화면이 보낸 값을 저장할 글자로 바꾼다."""
    if isinstance(raw_value, dict):
        raw_value = raw_value.get('name', '')
    value = str(raw_value).strip()
    return clean_dict_like_name(value) if field == 'manager' else value


def save_field(db: Session, order: Order, edit: FieldEdit):
    """저장하고 감사 기록까지 한꺼번에 확정한다. 판 번호가 어긋나면 ``RevisionError`` 가 난다."""
    request_body = json.dumps({'field': edit.field, 'value': edit.value}, sort_keys=True, ensure_ascii=False)
    outcome = execute_order_mutation(
        db,
        actor_user_id=edit.user_id,
        policy_id=MEASUREMENT_POLICY_ID,
        order_ids=[edit.order_id],
        expected_versions=edit.expected_versions,
        idempotency_key=edit.idempotency_key,
        scope_hash=hashlib.sha256(f'{MEASUREMENT_POLICY_ID}:{edit.order_id}'.encode()).hexdigest(),
        request_hash=hashlib.sha256(request_body.encode()).hexdigest(),
        mutation=lambda session, orders: _change(session, orders[0], edit),
    )
    _write_audit(order, edit)
    db.commit()
    return outcome


def _change(session: Session, order: Order, edit: FieldEdit) -> dict[int, list[str]]:
    """잠근 주문의 한 칸만 바꾼다. 주소가 바뀌면 지도 자리를 다시 찾도록 맡긴다."""
    if edit.field == 'address':
        reset_order_geocode_on_address_change(order, edit.value)
        enqueue_order_address_geocode(session, order, address=edit.value, actor_user_id=edit.user_id)
    else:
        sheet = copy.deepcopy(order.structured_data or {})
        if edit.field == 'manager':
            _set_manager(order, sheet, edit.value)
        else:
            sheet.setdefault('parties', {}).setdefault('customer', {})['phone'] = edit.value
            order.phone = edit.value
        order.structured_data = sheet
        flag_modified(order, 'structured_data')
        session.add(OrderEvent(
            order_id=order.id,
            event_type=MEASUREMENT_FIELD_EVENT,
            payload={'field': edit.field},
            created_by_user_id=edit.user_id,
        ))

    if isinstance(order.structured_data, dict):
        sync_erp_flat_columns(order, order.structured_data)
    order.structured_updated_at = datetime.datetime.now()
    return {order.id: [f'ORDER_DETAIL:{order.id}', 'ORDERS_INDEX', 'MEASUREMENT']}


def _set_manager(order: Order, sheet: dict, value: str) -> None:
    """쉼표로 여럿을 적으면 첫 사람이 대표다. 이름 모두는 ``names`` 에 남긴다."""
    parties = sheet.setdefault('parties', {})
    names = normalize_name_list(value)
    manager = parties.get('manager') if isinstance(parties.get('manager'), dict) else {}
    parties['manager'] = manager
    manager['name'] = names[0] if names else ''
    manager['names'] = names
    normalize_manager_party(sheet)
    order.manager_name = manager['name']


def _write_audit(order: Order, edit: FieldEdit) -> None:
    """무엇을 고쳤는지 남긴다. 손님 연락처와 주소의 값은 적지 않고, 담당 이름만 적는다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=edit.order_id, action="MEASUREMENT_UPDATED", note=field_label(edit.field), **context,
        ),
        edit.user_id,
        auto_commit=False,
        action="MEASUREMENT_UPDATED",
        target_type="order",
        target_id=int(edit.order_id),
        detail={
            "field": edit.field,
            **({"after": edit.value} if edit.field == "manager" else {}),
            **context,
        },
    )
