"""주문 등록 화면에서 보낸 칸을 살펴 주문으로 저장하고, 화면에 띄울 담당자 이름을 고른다."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.order_new.service.create import create_order, resolve_order_owner
from foms.core.auth import get_user_by_id, log_access
from foms.services.datetime_kst import get_today_kst, now_kst, now_utc_naive
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from foms.services.orders.order_create import OrderCreateError
from foms.services.orders.structured_data_readers import (
    first_product_name_from_structured_data,
)

logger = logging.getLogger("app")  # 운영 기록에 남는 이름을 옛것(current_app.logger)과 같게 둔다

Form = Mapping[str, str]

_DIRECT_OPTION_KEYS = ('product_name', 'standard', 'internal', 'color', 'option_detail', 'handle', 'misc', 'quote')
_REGIONAL_CHECKS = ('measurement_completed', 'regional_sales_order_upload', 'regional_blueprint_sent', 'regional_order_upload')
#: 폼에서 받은 글자를 그대로 주문에 적는 칸
_COPIED_FIELDS = (
    'received_date', 'received_time', 'customer_name', 'phone', 'address', 'product', 'notes',
    'measurement_date', 'measurement_time', 'completion_date', 'manager_name',
    'scheduled_date', 'as_received_date', 'as_completed_date',
)


@dataclass(frozen=True)
class FormResult:
    """폼을 처리한 결과. ``show_form`` 이면 다른 주소로 보내지 않고 등록 화면을 바로 그린다."""

    message: str
    saved: bool = False
    show_form: bool = False


def form_owner_user_id(form) -> Optional[int]:
    """폼의 ``sales_owner_id``(관리자 · 매니저가 고른 영업 담당자)를 숫자로 읽는다.

    Args:
        form: ``request.form``.

    Returns:
        고른 담당자의 사용자 번호. 비었으면 None(직원은 본인이 담당자가 된다).

    Raises:
        OrderCreateError: 값이 있는데 숫자가 아닐 때.
    """
    raw = (form.get('sales_owner_id') or '').strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise OrderCreateError('영업 담당자 지정이 올바르지 않습니다.') from exc


def save_order_form(db: Session, form: Form, user_id: Any) -> FormResult:
    """등록 화면이 보낸 폼으로 주문을 만들고 커밋한다. 만들다 난 오류는 부른 쪽이 되감는다."""
    create_mode = (form.get('create_mode') or 'LEGACY').upper().strip()
    if create_mode == 'ERP_ORDER':
        return _save_erp_order(db, form, user_id)
    return _save_plain_order(db, form, user_id)


def _save_erp_order(db: Session, form: Form, user_id: Any) -> FormResult:
    structured_data = _read_structured_data(form)
    if structured_data is None:
        return FormResult('ERP Order 데이터 형식이 올바르지 않습니다.')
    _put_form_into_structured_data(structured_data, form)
    contact = _contact_fields(structured_data, form)
    missing = _missing_labels(contact)
    if missing:
        return FormResult(f"필수 항목을 입력해주세요: {', '.join(missing)}")

    actor, owner_user_id = _actor_and_owner(db, form, user_id)
    create_order(
        db,
        actor_user_id=actor.id,
        owner_user_id=owner_user_id,
        order_fields=dict(
            received_date=form.get('received_date') or get_today_kst().strftime('%Y-%m-%d'),
            received_time=form.get('received_time') or now_kst().strftime('%H:%M'),
            **contact,
            options=None, notes=form.get('notes') or None, status='RECEIVED',
            raw_order_text=(form.get('raw_order_text') or '').strip(), structured_confidence=None,
        ),
        structured_data=structured_data,
        is_erp_order=True,
    )
    db.commit()
    return FormResult('ERP Order 주문이 성공적으로 추가되었습니다.', saved=True)


def _read_structured_data(form: Form) -> dict[str, Any] | None:
    """폼에 실려 온 주문서 JSON 을 읽는다. 비었거나 묶음이 아니면 빈 묶음, 읽지 못하면 None 이다."""
    text = (form.get('structured_data_json') or '').strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
    except Exception as exc:
        logger.warning("ERP Order structured_data_json parse failed: %s", exc, exc_info=True)
        return None
    return parsed if isinstance(parsed, dict) else {}


def _put_form_into_structured_data(structured_data: dict[str, Any], form: Form) -> None:
    """단계 · 담당 팀 · 긴급 · 실측일 · 시공일 칸을 주문서에 넣는다."""
    workflow = structured_data.setdefault('workflow', {})
    workflow['stage'] = (form.get('erp_stage') or 'RECEIVED').strip() or 'RECEIVED'
    workflow['stage_updated_at'] = now_utc_naive().isoformat()

    assignments = structured_data.setdefault('assignments', {})
    owner_team = (form.get('erp_owner_team') or '').strip()
    if owner_team:
        assignments['owner_team'] = owner_team

    flags = structured_data.setdefault('flags', {})
    if form.get('erp_urgent') == '1':
        flags['urgent'] = True
        urgent_reason = (form.get('erp_urgent_reason') or '').strip()
        if urgent_reason:
            flags['urgent_reason'] = urgent_reason

    schedule = structured_data.setdefault('schedule', {})
    for kind in ('measurement', 'construction'):
        date = (form.get(f'erp_{kind}_date') or '').strip()
        if date:
            schedule.setdefault(kind, {})['date'] = date


def _contact_fields(structured_data: dict[str, Any], form: Form) -> dict[str, str]:
    """고객명 · 전화 · 주소 · 제품명을 주문서에서 먼저 찾고, 없으면 폼 칸에서 읽는다."""
    def customer(key: str) -> Any:
        return ((structured_data.get('parties') or {}).get('customer') or {}).get(key)

    name = (customer('name') or form.get('erp_customer_name') or '').strip()
    phone = (customer('phone') or form.get('erp_customer_phone') or '').strip()
    site = structured_data.get('site') or {}
    address = (site.get('address_full') or site.get('address_main') or form.get('erp_address') or '').strip()
    product = (first_product_name_from_structured_data(structured_data) or form.get('erp_product') or '').strip()
    return {'customer_name': name, 'phone': phone, 'address': address, 'product': product}


def _missing_labels(contact: dict[str, str]) -> list[str]:
    """비었거나 임시 값 그대로인 칸의 이름을 모은다."""
    needed = (
        ('customer_name', ERP_DRAFT_PLACEHOLDER_CUSTOMER, '고객명'),
        ('phone', ERP_DRAFT_PLACEHOLDER_PHONE, '전화번호'),
        ('address', '-', '주소'),
        ('product', ERP_DRAFT_PLACEHOLDER_PRODUCT, '제품명'),
    )
    return [label for key, placeholder, label in needed if contact[key] in ('', placeholder)]


def _actor_and_owner(db: Session, form: Form, user_id: Any) -> tuple[Any, int]:
    """저장하는 사람과 영업 담당자 번호를 정한다."""
    actor = get_user_by_id(user_id)
    owner_user_id = resolve_order_owner(db, actor=actor, requested_owner_user_id=form_owner_user_id(form))
    return actor, owner_user_id


def _save_plain_order(db: Session, form: Form, user_id: Any) -> FormResult:
    for field in ('customer_name', 'phone', 'address', 'product'):
        if not form.get(field):
            return FormResult(f'{field} 필드는 필수입니다.')
    options = _options_text(form)
    try:
        payment_amount = int((form.get('payment_amount') or '').replace(',', '') or 0)
    except ValueError:
        return FormResult('결제금액은 숫자만 입력해주세요.', show_form=True)

    actor, owner_user_id = _actor_and_owner(db, form, user_id)
    order = create_order(
        db,
        actor_user_id=actor.id,
        owner_user_id=owner_user_id,
        order_fields=dict(
            {key: form.get(key) for key in _COPIED_FIELDS},
            options=options,
            status=form.get('status', 'RECEIVED'),
            payment_amount=payment_amount,
            **_kind_fields(form),
        ),
        is_erp_order=False,
    )
    # 커밋하면 주문과 사람을 다시 읽게 되므로 기록 글은 그 전에 만든다
    message = f"주문 #{order.id} ({order.customer_name}) 추가 - 담당자: {actor.name}"
    db.commit()
    log_access(message, user_id)
    return FormResult('주문이 성공적으로 추가되었습니다.', saved=True)


def _options_text(form: Form) -> str | None:
    """직접 입력한 옵션은 JSON 으로 묶고, 아니면 온라인 옵션 글을 그대로 쓴다."""
    if form.get('option_type') != 'direct':
        return form.get('options_online')
    return json.dumps({key: form.get(f'direct_{key}') for key in _DIRECT_OPTION_KEYS}, ensure_ascii=False)


def _kind_fields(form: Form) -> dict[str, Any]:
    """지방 · 자가 실측 · 수납장 칸. 지방 주문의 확인 칸은 지방일 때만 읽는다."""
    is_regional = 'is_regional' in form
    is_cabinet = 'is_cabinet' in form
    return {
        'is_regional': is_regional,
        'is_self_measurement': 'is_self_measurement' in form,
        'is_cabinet': is_cabinet,
        'cabinet_status': 'RECEIVED' if is_cabinet else None,
        **{key: is_regional and key in form for key in _REGIONAL_CHECKS},
        'construction_type': form.get('construction_type') if is_regional else None,
    }


def staff_choices(rows: Iterable[Any]) -> tuple[list[str], list[str]]:
    """담당자 목록 둘을 만든다. 영업 담당은 영업팀과 관리자, 시공 담당은 시공팀이다. 같은 이름은 한 번만 넣는다."""
    sales: dict[str, None] = {}
    construction: dict[str, None] = {}
    for raw_name, team, role in rows:
        name = (raw_name or '').strip()
        if not name:
            continue
        if team == 'SALES' or role == 'ADMIN':
            sales[name] = None
        if team == 'CONSTRUCTION':
            construction[name] = None
    return list(sales), list(construction)
