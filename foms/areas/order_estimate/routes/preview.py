"""주문 화면 견적서 탭이 부르는 주소."""

import logging

from flask import jsonify

from foms.areas.order_estimate.schemas.status import ESTIMATE_LEGAL_NOTICE
from foms.areas.order_estimate.service.from_order import extract_estimate_data_from_order
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.estimate_defaults import resolve_estimate_company_info, resolve_estimate_payment_info
from models import Order

logger = logging.getLogger("foms.api.erp_estimates")


def _supplier_and_account(is_factory2: bool) -> dict:
    """공급자와 결제 계좌. 화면에서 계약 회사를 바꾸면 바로 갈아 끼우도록 두 벌을 함께 보낸다."""
    companies = {'default': resolve_estimate_company_info(False), 'factory2': resolve_estimate_company_info(True)}
    payments = {'default': resolve_estimate_payment_info(False), 'factory2': resolve_estimate_payment_info(True)}
    used = 'factory2' if is_factory2 else 'default'
    return {
        'company_info': companies[used],
        'payment_info': payments[used],
        'company_info_variants': companies,
        'payment_info_variants': payments,
    }


@login_required
def get_estimate_preview(order_id: int):
    """주문 하나로 만든 견적서를 준다. 저장하지는 않는다."""
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return jsonify({'success': False, 'error': '주문을 찾을 수 없습니다.'}), 404

    try:
        data = extract_estimate_data_from_order(order)
    except Exception:
        logger.exception("견적서 프리뷰 추출 실패: order_id=%d", order_id)
        return jsonify({'success': False, 'error': '견적서 데이터를 불러오는 중 오류가 발생했습니다.'}), 500

    data.update(_supplier_and_account(data['factory2']))
    data['legal_notice'] = ESTIMATE_LEGAL_NOTICE

    return jsonify({'success': True, 'data': data})


NEW_VIEWS = {
    "erp_estimates.get_estimate_preview": get_estimate_preview,
}
