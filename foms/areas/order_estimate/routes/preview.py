"""주문 화면 견적서 탭이 부르는 주소."""

import logging

from flask import jsonify

from foms.areas.order_estimate.schemas.status import ESTIMATE_LEGAL_NOTICE
from foms.areas.order_estimate.service.from_order import extract_estimate_data_from_order, is_factory2_order
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.estimate_defaults import resolve_estimate_company_info, resolve_estimate_payment_info
from models import Order

logger = logging.getLogger("foms.api.erp_estimates")


def _is_factory2(order: Order) -> bool:
    """주문 structured_data.flags.factory2 여부."""
    return is_factory2_order(order.structured_data or {})


def _company_info_for_order(order: Order) -> dict:
    """주문 structured_data.flags.factory2에 따라 공급자 정보를 선택한다."""
    return resolve_estimate_company_info(_is_factory2(order))


def _payment_info_for_order(order: Order) -> dict:
    """주문 structured_data.flags.factory2에 따라 결제정보를 선택한다."""
    return resolve_estimate_payment_info(_is_factory2(order))


def _estimate_info_variants() -> dict:
    """견적 프리뷰 UI에서 라홈시스템 계약 체크 토글 시 클라이언트가 즉시 전환할 수 있도록 변형 목록."""
    return {
        'company_info': {
            'default': resolve_estimate_company_info(False),
            'factory2': resolve_estimate_company_info(True),
        },
        'payment_info': {
            'default': resolve_estimate_payment_info(False),
            'factory2': resolve_estimate_payment_info(True),
        },
    }


@login_required
def get_estimate_preview(order_id: int):
    """주문의 structured_data에서 견적서 프리뷰 데이터를 추출한다."""
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return jsonify({'success': False, 'error': '주문을 찾을 수 없습니다.'}), 404

    try:
        data = extract_estimate_data_from_order(order)
    except Exception:
        logger.exception("견적서 프리뷰 추출 실패: order_id=%d", order_id)
        return jsonify({'success': False, 'error': '견적서 데이터를 불러오는 중 오류가 발생했습니다.'}), 500

    variants = _estimate_info_variants()
    data['company_info'] = _company_info_for_order(order)
    data['payment_info'] = _payment_info_for_order(order)
    data['company_info_variants'] = variants['company_info']
    data['payment_info_variants'] = variants['payment_info']
    data['legal_notice'] = ESTIMATE_LEGAL_NOTICE

    return jsonify({'success': True, 'data': data})


NEW_VIEWS = {
    "erp_estimates.get_estimate_preview": get_estimate_preview,
}
