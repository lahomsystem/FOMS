"""폼으로 고친 값을 주문에 적고, 바뀐 칸의 기록과 함께 저장한다."""

import uuid
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.order_edit.service.edit_document import apply_edit_to_structured_data
from foms.areas.order_edit.service.edit_form import Changes, Form
from foms.areas.order_edit.service.ledger import (
    REGIONAL_CHECKLIST_FIELDS,
    checklist_ledger_changes,
    flat_change,
    flat_ledger_changes,
)
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.logistics_overlay import close_logistics_before_main
from foms.services.order_geocode import (
    clear_order_geocode_coords,
    reset_order_geocode_on_address_change,
)
from foms.services.order_hold.gate import pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from models import Order

#: 폼에서 읽은 값의 이름. `read_form_values` 가 돌려주는 차례와 같다.
FORM_VALUES = (
    'received_date', 'received_time', 'customer_name', 'phone', 'address', 'product', 'notes', 'status',
    'measurement_date', 'measurement_time', 'completion_date', 'manager_name', 'scheduled_date',
    'as_received_date', 'as_completed_date', 'shipping_scheduled_date', 'options_data_json_to_save',
)
#: 주소와 옵션을 적은 다음에 그대로 적는 칸.
_WRITTEN_AFTER_OPTIONS = (
    'notes', 'status', 'measurement_date', 'measurement_time', 'completion_date', 'manager_name', 'scheduled_date',
    'as_received_date', 'as_completed_date', 'shipping_scheduled_date',
)


class FormEdit(NamedTuple):
    """폼에서 읽은 값과, 고치기 전 주문과 견주어 모은 것."""

    values: dict[str, Any]
    changes: Changes
    is_regional: bool
    is_self_measurement: bool
    construction_type: str | None
    payment_amount: int


class SavedEdit(NamedTuple):
    """저장한 결과."""

    change_set_id: str
    ledger_changes: list[dict[str, Any]]
    site_address_changed: bool


def _write_columns(order: Order, edit: FormEdit) -> None:
    """폼 값을 주문 칸에 적는다. 주소가 바뀌었으면 지도 좌표도 함께 비운다."""
    values = edit.values
    for name in ('received_date', 'received_time', 'customer_name', 'phone'):
        setattr(order, name, values[name])
    if 'address' in edit.changes:
        reset_order_geocode_on_address_change(order, values['address'])
    else:
        order.address = values['address']
    order.product = values['product']
    order.options = values['options_data_json_to_save']
    for name in _WRITTEN_AFTER_OPTIONS:
        setattr(order, name, values[name])
    order.payment_amount = edit.payment_amount
    order.is_regional = edit.is_regional
    order.is_self_measurement = edit.is_self_measurement


def _write_cabinet(order: Order, changes: Changes, is_cabinet: bool) -> dict[str, Any] | None:
    """수납장 표시를 적는다. 표시를 켜고 끄면 수납장 상태도 따라 바뀌므로, 그 기록을 돌려준다."""
    if bool(order.is_cabinet) != is_cabinet:
        changes['is_cabinet'] = {'old': order.is_cabinet, 'new': is_cabinet}
    order.is_cabinet = is_cabinet
    before = order.cabinet_status
    if not is_cabinet:
        order.cabinet_status = None
    elif not before:
        order.cabinet_status = 'RECEIVED'
    return flat_change('cabinet_status', before, order.cabinet_status)


def _write_checklist(order: Order, form: Form) -> list[dict[str, Any]]:
    """지방 주문이면 확인 항목 여섯 칸을 적고, 바뀐 칸의 기록을 돌려준다."""
    before = {name: bool(getattr(order, name, False)) for name in REGIONAL_CHECKLIST_FIELDS}
    if order.is_regional:
        for name in REGIONAL_CHECKLIST_FIELDS:
            setattr(order, name, name in form)
    return checklist_ledger_changes(order, before)


def save_form_edit(db: Session, order: Order, edit: FormEdit, form: Form, actor_id: int | None) -> SavedEdit:
    """폼으로 고친 값을 주문에 적고, 바뀐 칸의 기록과 함께 커밋한다.

    수납장 표시가 바뀌었으면 `edit.changes` 에도 더한다.

    Args:
        db: DB 세션.
        order: 고칠 주문.
        edit: 폼에서 읽어 모은 것.
        form: 화면이 보낸 폼.
        actor_id: 고친 사람의 번호.

    Returns:
        함께 저장한 기록의 묶음 번호, 기록한 칸 목록, 문서의 현장 주소가 바뀌었는지.
    """
    values, changes = edit.values, edit.changes
    if 'status' in changes:
        pass_hold_on_write(db, order, values['status'], actor_id)
        # 물류 표시가 남아 있으면 바꾼 상태가 다시 '설치예정'으로 보인다. 그래서 먼저 닫는다.
        close_logistics_before_main(db, order, values['status'], actor_id=actor_id)
    _write_columns(order, edit)
    if 'status' in changes:
        stay_on_hold(order)
    cabinet_change = _write_cabinet(order, changes, 'is_cabinet' in form)
    order.construction_type = edit.construction_type
    site_changed, document_changes = apply_edit_to_structured_data(
        order, values['measurement_date'], values['measurement_time'], values['scheduled_date'],
        values['customer_name'], values['phone'],
    )
    if site_changed and 'address' not in changes:
        clear_order_geocode_coords(order)
    checklist_changes = _write_checklist(order, form)
    ledger_changes = [*document_changes, *flat_ledger_changes(changes)]
    if cabinet_change:
        ledger_changes.append(cabinet_change)
    ledger_changes.extend(checklist_changes)
    change_set_id = str(uuid.uuid4())
    record_field_changes(
        db, ledger_changes, order_id=int(order.id), actor_user_id=actor_id, change_set_id=change_set_id,
    )
    db.commit()
    return SavedEdit(change_set_id, ledger_changes, site_changed)
