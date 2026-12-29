"""고치기 화면이 보낸 값을 읽고 주문과 견주어 바뀐 칸을 모은다."""

import json
from collections.abc import Callable, Mapping
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.order_edit.service.ledger import erp_sd_customer
from foms.areas.order_rules.service.construction_type import normalize_regional_construction_type
from foms.areas.order_rules.service.item_construction_done import blocked_message
from foms.areas.order_rules.service.items_construction_gate import items_gate_blocks_locked
from foms.areas.order_rules.service.state_axes import open_as_outranks_main_status_write
from foms.services.order_hold.ask import left_as_is_note
from models import Order

Form = Mapping[str, str]
#: 화면에 띄울 안내 글과 종류를 받는 함수.
Tell = Callable[[str, str], object]
Changes = dict[str, dict[str, Any]]

#: 직접 적는 옵션의 칸 이름 → 옛 옵션 글에 한글로 적힌 이름.
_DIRECT_OPTIONS = {
    'product_name': '제품명', 'standard': '규격', 'internal': '내부', 'color': '색상',
    'option_detail': '상세옵션', 'handle': '손잡이', 'misc': '기타', 'quote': '견적내용',
}
#: 상태를 정한 뒤에 읽는 칸. 상태를 정하면서 주문을 다시 읽을 수 있어 차례를 지킨다.
_READ_AFTER_STATUS = (
    'measurement_date', 'measurement_time', 'completion_date', 'manager_name', 'scheduled_date',
    'as_received_date', 'as_completed_date', 'shipping_scheduled_date',
)
#: 그대로 견주는 칸. 바뀐 내용은 이 차례로 적힌다.
_COMPARED = (
    'received_date', 'received_time', 'customer_name', 'phone', 'address', 'product', 'options', 'notes', 'status',
    *_READ_AFTER_STATUS,
)


def _direct_options(saved: Mapping[str, Any], names: Mapping[str, str]) -> dict[str, Any]:
    """직접 적은 옵션 여덟 칸. names 는 칸 이름 → 저장된 이름이고, 없는 칸은 빈 글자로 둔다."""
    return {name: saved[key] if key in saved else '' for name, key in names.items()}


def parse_order_options(order: Order) -> tuple[Any, Any, dict[str, Any]]:
    """주문의 옵션 글(options)을 풀어 화면에 채울 값으로 만든다.

    Args:
        order: 주문 ORM 인스턴스.

    Returns:
        (option_type, online_options, direct_options) 묶음.
    """
    blank = dict.fromkeys(_DIRECT_OPTIONS, '')
    written = getattr(order, 'options', None)
    if not written:
        return 'online', '', blank
    try:
        saved = json.loads(str(written))
    except json.JSONDecodeError:
        saved = None
    same_names = {name: name for name in _DIRECT_OPTIONS}
    if isinstance(saved, dict):
        if 'option_type' in saved:
            kind = saved['option_type']
            if kind == 'direct' and 'details' in saved:
                return kind, '', _direct_options(saved['details'], same_names)
            return kind, saved.get('online_options_summary', '') if kind == 'online' else '', blank
        for names in (same_names, _DIRECT_OPTIONS):
            if any(key in saved for key in names.values()):
                return 'direct', '', _direct_options(saved, names)
    return 'online', str(written), blank


def _now(order: Order, name: str) -> Any:
    """주문에 지금 적힌 값. 비었으면 빈 글자."""
    return getattr(order, name, None) or ''


def _sent(form: Form, order: Order, name: str) -> Any:
    """폼이 보낸 값. 그 칸을 안 보냈으면 주문의 지금 값."""
    return form.get(name, _now(order, name))


def _status_to_write(order: Order, db: Session, form: Form, tell: Tell) -> str:
    """저장할 상태 글. 바꾸면 안 되는 주문이면 까닭을 알리고 지금 상태를 돌려준다."""
    status = _sent(form, order, 'status')
    if status != _now(order, 'status') and open_as_outranks_main_status_write(order, status):
        status = _now(order, 'status')
        tell('AS 접수 중인 주문이라 주문 상태는 그대로 두었습니다. AS 표시는 그대로 남습니다.', 'info')
    # 시공이 남은 제품이 있으면 CS · 완료로 바꾸지 않는다. 주문을 잠그고 새로 읽은 값으로 본다.
    if status != _now(order, 'status') and items_gate_blocks_locked(db, order, status):
        status = _now(order, 'status')
        tell(f"{blocked_message(getattr(order, 'structured_data', None))}. 주문 상태는 그대로 두고 나머지만 저장했어요.", 'warning')
    # 이 폼은 물음 창을 띄울 수 없다. 보류한 주문의 단계를 바꾸거나 보류를 고르면 상태는 그대로 둔다.
    if status != _now(order, 'status') and (hold_note := left_as_is_note(order, status)):
        status = _now(order, 'status')
        tell(hold_note, 'warning')
    return status


def _options_to_save(order: Order, form: Form) -> str | None:
    """저장할 옵션 글(JSON). 폼이 옵션을 안 보냈으면 주문의 지금 글."""
    if 'option_type' not in form:
        return getattr(order, 'options', None)
    if form.get('option_type') == 'direct':
        details = {name: form.get(f'direct_{name}', '') for name in _DIRECT_OPTIONS}
        return json.dumps({'option_type': 'direct', 'details': details}, ensure_ascii=False)
    summary = form.get('options_online', '')
    return json.dumps({'option_type': 'online', 'online_options_summary': summary}, ensure_ascii=False)


def read_form_values(order: Order, db: Session, form: Form, tell: Tell) -> tuple[Any, ...]:
    """폼에서 칸 값을 읽는다(안 보낸 칸은 주문의 지금 값을 쓴다).

    Args:
        order: 주문 ORM 인스턴스.
        db: DB 세션.
        form: 화면이 보낸 폼.
        tell: 안내 글을 띄우는 함수.

    Returns:
        (received_date, received_time, customer_name, phone, address, product, notes, status,
        measurement_date, measurement_time, completion_date, manager_name, scheduled_date,
        as_received_date, as_completed_date, shipping_scheduled_date, 저장할 옵션 글) 묶음.
    """
    received = [_sent(form, order, name) for name in ('received_date', 'received_time')]
    # 고객명 · 전화를 안 보냈으면 주문 문서의 값이 먼저다. 주문 칸에는 옛 값이 남아 있을 수 있다.
    in_document = erp_sd_customer(order)
    customer_name = form.get('customer_name', (in_document.get('name') or '').strip() or _now(order, 'customer_name'))
    phone = form.get('phone', (in_document.get('phone') or '').strip() or _now(order, 'phone'))
    middle = [_sent(form, order, name) for name in ('address', 'product', 'notes')]
    status = _status_to_write(order, db, form, tell)
    later = [_sent(form, order, name) for name in _READ_AFTER_STATUS]
    return (*received, customer_name, phone, *middle, status, *later, _options_to_save(order, form))


def _note_switch(changes: Changes, order: Order, name: str, new: bool) -> None:
    """켜고 끄는 칸이 바뀌었으면 적는다. 빈 값과 꺼짐은 같은 것으로 본다."""
    if bool(getattr(order, name, False)) != new:
        changes[name] = {'old': getattr(order, name, None), 'new': new}


def _note(changes: Changes, order: Order, name: str, new: Any) -> None:
    """칸 값이 바뀌었으면 적는다."""
    old = getattr(order, name, None)
    if old != new:
        changes[name] = {'old': old, 'new': new}


def _construction_type(order: Order, form: Form, can_set_flags: bool, tell: Tell) -> str:
    """지방 주문의 시공 구분. 없거나 모르는 값이면 알리고 ValueError 를 올린다."""
    now = getattr(order, 'construction_type', None)
    asked = form.get('construction_type', now) if can_set_flags else now
    found = normalize_regional_construction_type(asked)
    if found:
        return found
    if str(asked or '').strip():
        tell('시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.', 'error')
        raise ValueError("Invalid construction_type")
    tell('지방주문 구분(하우드/협력사)을 선택해주세요.', 'error')
    raise ValueError("Missing construction_type")


def _payment_amount(order: Order, form: Form, tell: Tell) -> int:
    """결제금액. 칸을 비워 보냈으면 0 이고, 숫자가 아니면 알리고 ValueError 를 올린다."""
    if 'payment_amount' not in form:
        return getattr(order, 'payment_amount', 0) or 0
    try:
        return int(form.get('payment_amount', '').replace(',', '') or 0)
    except ValueError as error:
        tell('결제금액은 숫자만 입력해주세요.', 'error')
        raise ValueError("Invalid payment amount") from error


def collect_form_changes(
    order: Order, values: Mapping[str, Any], form: Form, can_set_flags: bool, tell: Tell,
) -> tuple[Changes, bool, bool, str | None, int]:
    """폼 값과 주문의 지금 값을 견주어 바뀐 칸을 모은다(주문을 고치기 전에 부른다).

    시공 구분이나 결제금액이 잘못되면 안내 글을 띄우고 ValueError 를 올린다.

    Args:
        order: 주문 ORM 인스턴스.
        values: `read_form_values` 로 읽은 값(칸 이름 → 값).
        form: 화면이 보낸 폼.
        can_set_flags: 지방 주문 표시와 시공 구분을 바꿀 수 있는 사람인지.
        tell: 안내 글을 띄우는 함수.

    Returns:
        (바뀐 칸, 지방 주문인지, 자가 실측인지, 시공 구분, 결제금액) 묶음.
    """
    changes: Changes = {}
    for name in _COMPARED:
        _note(changes, order, name, values[name])
    # 바꿀 수 없는 사람의 화면은 지방 주문 칸을 안 보낸다. 끈 것으로 읽으면 지방 목록에서 주문이 사라진다.
    is_regional = 'is_regional' in form if can_set_flags else bool(getattr(order, 'is_regional', False))
    _note_switch(changes, order, 'is_regional', is_regional)
    is_self_measurement = 'is_self_measurement' in form
    _note_switch(changes, order, 'is_self_measurement', is_self_measurement)
    _note_switch(changes, order, 'measurement_completed', 'measurement_completed' in form)
    construction_type = _construction_type(order, form, can_set_flags, tell) if is_regional else None
    _note(changes, order, 'construction_type', construction_type)
    payment_amount = _payment_amount(order, form, tell)
    _note(changes, order, 'payment_amount', payment_amount)
    return changes, is_regional, is_self_measurement, construction_type, payment_amount
