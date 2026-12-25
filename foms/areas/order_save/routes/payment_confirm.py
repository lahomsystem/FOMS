"""입금 확인을 적는 주소."""

import copy

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_save.schemas.save import _PAYMENT_TYPE_LABELS, logger
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.balance_payment_method import normalize_balance_method
from foms.web.auth import log_access, role_required
from models import Order, User


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_payment_confirm(order_id):
    """예약금/잔금 확인 토글 API."""
    db = get_db()
    try:
        order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        payment_type = payload.get('type')
        confirmed = payload.get('confirmed', False)

        if payment_type not in ['deposit', 'balance']:
            return jsonify({'success': False, 'message': '잘못된 결제 타입입니다.'}), 400

        structured_data = copy.deepcopy(order.structured_data) if isinstance(order.structured_data, dict) else {}
        if 'payment' not in structured_data or not isinstance(structured_data['payment'], dict):
            structured_data['payment'] = {}
        
        payment_obj = structured_data['payment']
        now_str = now_utc_naive().isoformat()  # naive UTC 규약(서버 시간대 무관)
        
        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first() if user_id else None
        user_name = user.name if user and hasattr(user, 'name') else (session.get('username') or 'SYSTEM')

        if payment_type == 'deposit':
            payment_obj['deposit_confirmed'] = confirmed
            payment_obj['deposit_confirmed_at'] = now_str if confirmed else None
            payment_obj['deposit_confirmed_by'] = user_name if confirmed else None
            payment_obj['deposit_confirmed_by_user_id'] = user_id if confirmed else None
        else:
            payment_obj['balance_confirmed'] = confirmed
            payment_obj['balance_confirmed_at'] = now_str if confirmed else None
            payment_obj['balance_confirmed_by'] = user_name if confirmed else None
            payment_obj['balance_confirmed_by_user_id'] = user_id if confirmed else None
            if confirmed:
                method, method_text = normalize_balance_method(
                    payload.get('balance_method'), payload.get('balance_method_text')
                )
            else:
                method, method_text = None, None
            payment_obj['balance_method'] = method
            payment_obj['balance_method_text'] = method_text

        order.structured_data = structured_data
        flag_modified(order, 'structured_data')

        audit_context = order_audit_context(order)
        audit_action = 'PAYMENT_CONFIRMED' if confirmed else 'PAYMENT_CONFIRM_CLEARED'
        log_access(
            describe_order_action(
                order_id=order_id, action=audit_action,
                note=_PAYMENT_TYPE_LABELS.get(payment_type, payment_type), **audit_context,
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

        db.commit()
        # P1-2: 이 경로가 바꾸는 값은 payment.{deposit,balance}_confirmed(_at/_by/_by_user_id)
        # 뿐이고 단계·날짜·검색 필드는 그대로다. 7 family 캐시 DTO 어디에도 결제 확인 값이 없다
        # (읽는 곳은 정산·알림톡·완료 대시보드 — 모두 캐시 밖). broad 대신 orders 만 여유로 비운다.
        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        ret_payment = {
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

        return jsonify({'success': True, 'payment': ret_payment})
    except Exception as e:
        db.rollback()
        logger.exception("[ERP_ORDER] payment-confirm 오류: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500
