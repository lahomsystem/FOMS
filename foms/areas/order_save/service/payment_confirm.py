"""예약금 · 잔금을 받았다는 확인을 적거나 지운다."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.balance_payment_method import normalize_balance_method
from foms.areas.order_save.queries.payment_confirm import find_user, lock_active_order
from foms.areas.order_save.schemas.save import PAYMENT_TYPE_LABELS, logger
from foms.core.auth import log_access
from foms.core.cache import DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context

Answer = tuple[dict[str, Any], int]


def confirm_payment(order_id: Any, read_payload: Callable[[], Any], user_id: Any, username: Any) -> Answer:
    """입금 확인을 적고 ``(본문, 상태 번호)`` 를 준다. 본문은 주문을 찾은 뒤에 읽는다."""
    db = get_db()
    try:
        return _confirm(db, order_id, read_payload, user_id, username)
    except Exception as e:  # noqa: BLE001 — 어디서 실패하든 되감고, 화면이 읽는 500 답을 준다
        db.rollback()
        logger.exception("[ERP_ORDER] payment-confirm 오류: %s", e)
        return {'success': False, 'message': '입금 확인을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'}, 500


def _confirm(db: Any, order_id: Any, read_payload: Callable[[], Any], user_id: Any, username: Any) -> Answer:
    order = lock_active_order(db, order_id)
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404

    payload = read_payload() or {}
    payment_type = payload.get('type')
    confirmed = payload.get('confirmed', False)
    if payment_type not in ['deposit', 'balance']:
        return {'success': False, 'message': '잘못된 결제 타입입니다.'}, 400

    structured_data = copy.deepcopy(order.structured_data) if isinstance(order.structured_data, dict) else {}
    if 'payment' not in structured_data or not isinstance(structured_data['payment'], dict):
        structured_data['payment'] = {}
    payment_obj = structured_data['payment']
    now_str = now_utc_naive().isoformat()  # 서버 시간대와 상관없이 UTC 로 적는다
    user_name = _confirmer_name(db, user_id, username)
    if payment_type == 'deposit':
        _stamp(payment_obj, 'deposit', confirmed, now_str, user_name, user_id)
    else:
        _stamp(payment_obj, 'balance', confirmed, now_str, user_name, user_id)
        _stamp_balance_method(payment_obj, confirmed, payload)
    order.structured_data = structured_data
    flag_modified(order, 'structured_data')

    _write_audit(order, order_id, payment_type, confirmed, payment_obj, user_id)
    db.commit()
    # 이 길이 바꾸는 입금 확인 값은 현황판 캐시 어디에도 실리지 않는다. 넓게 비우지 않고 주문 묶음만 비운다.
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
    return {'success': True, 'payment': _payment_answer(payment_obj)}, 200


def _confirmer_name(db: Any, user_id: Any, username: Any) -> Any:
    """확인한 사람으로 적을 이름. 로그인한 사람을 찾지 못하면 로그인 이름, 그것도 없으면 SYSTEM 이다."""
    user = find_user(db, user_id) if user_id else None
    return user.name if user and hasattr(user, 'name') else (username or 'SYSTEM')


def _stamp(payment_obj: dict, kind: str, confirmed: Any, now_str: str, user_name: Any, user_id: Any) -> None:
    """확인했으면 때와 사람을 적고, 풀었으면 비운다."""
    payment_obj[f'{kind}_confirmed'] = confirmed
    payment_obj[f'{kind}_confirmed_at'] = now_str if confirmed else None
    payment_obj[f'{kind}_confirmed_by'] = user_name if confirmed else None
    payment_obj[f'{kind}_confirmed_by_user_id'] = user_id if confirmed else None


def _stamp_balance_method(payment_obj: dict, confirmed: Any, payload: Any) -> None:
    """잔금을 받은 수단. 확인을 풀면 함께 비운다."""
    if confirmed:
        method, method_text = normalize_balance_method(
            payload.get('balance_method'), payload.get('balance_method_text')
        )
    else:
        method, method_text = None, None
    payment_obj['balance_method'] = method
    payment_obj['balance_method_text'] = method_text


def _write_audit(order: Any, order_id: Any, payment_type: str, confirmed: Any, payment_obj: dict, user_id: Any) -> None:
    """누가 어느 돈을 확인했거나 풀었는지 감사 기록에 남긴다. 커밋은 부른 쪽이 한다."""
    audit_context = order_audit_context(order)
    audit_action = 'PAYMENT_CONFIRMED' if confirmed else 'PAYMENT_CONFIRM_CLEARED'
    log_access(
        describe_order_action(
            order_id=order_id, action=audit_action,
            note=PAYMENT_TYPE_LABELS.get(payment_type, payment_type), **audit_context,
        ),
        user_id,
        auto_commit=False,
        action=audit_action, target_type='order', target_id=int(order_id),
        detail={
            'payment_type': payment_type, 'confirmed': bool(confirmed),
            **({'balance_method': payment_obj.get('balance_method'),
                'balance_method_text': payment_obj.get('balance_method_text')}
               if payment_type == 'balance' else {}),
            **audit_context,
        },
    )


def _payment_answer(payment_obj: dict) -> dict[str, Any]:
    """화면에 돌려줄 결제 칸."""
    return {
        'deposit': payment_obj.get('deposit', 0),
        'discount': payment_obj.get('discount', 0),
        'cash_receipt': payment_obj.get('cash_receipt') or '',
        'deposit_confirmed': payment_obj.get('deposit_confirmed', False),
        'deposit_confirmed_at': payment_obj.get('deposit_confirmed_at'),
        'deposit_confirmed_by': payment_obj.get('deposit_confirmed_by'),
        'deposit_confirmed_by_user_id': payment_obj.get('deposit_confirmed_by_user_id'),
        'balance_confirmed': payment_obj.get('balance_confirmed', False),
        'balance_confirmed_at': payment_obj.get('balance_confirmed_at'),
        'balance_confirmed_by': payment_obj.get('balance_confirmed_by'),
        'balance_confirmed_by_user_id': payment_obj.get('balance_confirmed_by_user_id'),
        'balance_method': payment_obj.get('balance_method'),
        'balance_method_text': payment_obj.get('balance_method_text'),
    }
