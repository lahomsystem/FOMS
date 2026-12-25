"""견적을 주문에 잇고 끊는 주소."""

import logging

from flask import jsonify, request, session
from sqlalchemy import or_

from foms.areas.estimate.queries.order_link import _clear_wdc_estimate_meta_link
from foms.areas.estimate.routes.answers import _not_found
from foms.areas.estimate.service.freelancer import (
    ORDER_NOT_FOUND_MSG,
    can_read_estimate,
    can_use_order,
    current_freelancer,
    own_order_filters,
)
from foms.areas.estimate.service.order_payload import _build_order_match_payload, _build_order_payment_payload
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.erp_display import _normalize_for_search
from foms.web.auth import log_access
from models import Order
from wdcalculator_db import get_wdcalculator_db
from wdcalculator_models import Estimate, EstimateOrderMatch

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_match_order():
    try:
        data = request.get_json()
        estimate_id = data.get('estimate_id')
        order_id = data.get('order_id')
        if not estimate_id or not order_id:
            return jsonify({'success': False, 'message': '견적 ID와 주문 ID가 필요합니다.'})
        wd_db = get_wdcalculator_db()
        freelancer = current_freelancer()
        if freelancer is not None:  # 켜진 프리랜서 — 내 주문에, 내가 볼 수 있는 견적만 잇는다
            if not can_use_order(freelancer, order_id):
                return _not_found(ORDER_NOT_FOUND_MSG)
            if not can_read_estimate(wd_db, freelancer, estimate_id):
                return _not_found('견적을 찾을 수 없습니다.')
        estimate = wd_db.query(Estimate).filter(Estimate.id == estimate_id).first()
        if not estimate:
            return jsonify({'success': False, 'message': '견적을 찾을 수 없습니다.'})
        foms_db = get_db()
        order = foms_db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'})
        existing = wd_db.query(EstimateOrderMatch).filter(
            EstimateOrderMatch.estimate_id == estimate_id, EstimateOrderMatch.order_id == order_id
        ).first()
        if existing:
            return jsonify({'success': False, 'message': '이미 매칭된 주문입니다.'})
        match = EstimateOrderMatch(estimate_id=estimate_id, order_id=order_id)
        wd_db.add(match)
        wd_db.commit()
        log_access(
            describe_action("ESTIMATE_ORDER_MATCHED",
                            target_label=f"견적 #{estimate_id}", note=f"주문 #{order_id}"),
            session.get('user_id'),
            action="ESTIMATE_ORDER_MATCHED", target_type="order",
            target_id=int(order_id), detail={"estimate_id": estimate_id, "order_id": order_id},
        )
        return jsonify({'success': True, 'message': '견적과 주문이 매칭되었습니다.', 'match_id': match.id})
    except Exception:
        wd_db = get_wdcalculator_db()
        wd_db.rollback()
        logger.exception("WDC 견적-주문 매칭 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_unmatch_order():
    """주문-견적 매칭(EstimateOrderMatch)을 해제하고 meta.wdc_estimate_id 링크를 제거한다.

    견적(Estimate) 레코드 자체는 삭제하지 않는다.
    """
    wd_db = get_wdcalculator_db()
    foms_db = get_db()
    try:
        data = request.get_json() or {}
        estimate_id = data.get('estimate_id')
        order_id = data.get('order_id')
        if not order_id:
            return jsonify({'success': False, 'message': '주문 ID가 필요합니다.'})
        freelancer = current_freelancer()
        if freelancer is not None and not can_use_order(freelancer, order_id):  # 내 주문의 이음만 푼다
            return _not_found(ORDER_NOT_FOUND_MSG)
        order = foms_db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'})
        removed = 0
        if estimate_id:
            match = wd_db.query(EstimateOrderMatch).filter(
                EstimateOrderMatch.estimate_id == estimate_id,
                EstimateOrderMatch.order_id == order_id,
            ).first()
            if not match:
                return jsonify({'success': False, 'message': '매칭된 견적을 찾을 수 없습니다.'})
            wd_db.delete(match)
            wd_db.commit()
            removed = 1
            try:
                _clear_wdc_estimate_meta_link(foms_db, order, estimate_id)
            except Exception:
                logger.warning("[unmatch-order] meta.wdc_estimate_id 제거 실패(계속 진행)", exc_info=True)
        else:
            matches = wd_db.query(EstimateOrderMatch).filter(
                EstimateOrderMatch.order_id == order_id
            ).all()
            for match in matches:
                wd_db.delete(match)
                removed += 1
            wd_db.commit()
            try:
                _clear_wdc_estimate_meta_link(foms_db, order, None)
            except Exception:
                logger.warning("[unmatch-order] meta.wdc_estimate_id 제거 실패(계속 진행)", exc_info=True)
        log_access(
            describe_action("ESTIMATE_ORDER_UNMATCHED", target_label=f"주문 #{order_id}",
                            note=f"{removed}건 해제"),
            session.get('user_id'),
            action="ESTIMATE_ORDER_UNMATCHED", target_type="order",
            target_id=int(order_id), detail={"order_id": order_id, "removed": removed},
        )
        return jsonify({
            'success': True,
            'message': '견적 매칭이 해제되었습니다.',
            'removed': removed,
        })
    except Exception:
        wd_db.rollback()
        foms_db.rollback()
        logger.exception("WDC 견적 매칭 해제 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_get_order_estimates(order_id):
    try:
        foms_db = get_db()
        order = foms_db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'})
        wd_db = get_wdcalculator_db()
        matches = wd_db.query(EstimateOrderMatch).filter(EstimateOrderMatch.order_id == order_id).all()  # perf-ok: single-order estimate matches
        # N+1 제거: match별 단건 조회 대신 estimate_id 배치 조회(in_). 매칭 순서·중복·누락 의미 보존.
        estimate_ids = [m.estimate_id for m in matches]
        estimates = []
        if estimate_ids:
            est_rows = wd_db.query(Estimate).filter(Estimate.id.in_(estimate_ids)).all()  # perf-ok: estimate_id.in_ from order matches
            est_by_id = {e.id: e for e in est_rows}
            estimates = [est_by_id[eid].to_dict() for eid in estimate_ids if eid in est_by_id]
        order_payment = _build_order_payment_payload(order)
        return jsonify({
            'success': True,
            'estimates': estimates,
            'count': len(estimates),
            'order_payment': order_payment,
            'order_payment_amount': order_payment['amount'],
            'order_payment_label': order_payment['label'],
        })
    except Exception:
        logger.exception("주문 견적 조회 실패 order_id=%s", order_id)
        return jsonify({'success': False, 'message': '견적을 불러오는 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_search_orders():
    try:
        customer_name = (request.args.get('customer_name') or '').strip()
        if not customer_name:
            return jsonify({'success': False, 'message': '고객명을 입력해주세요.'})
        foms_db = get_db()
        search_term = f'%{customer_name}%'
        structured_customer_name = Order.structured_data[('parties', 'customer', 'name')].as_string()
        freelancer = current_freelancer()
        # 켜진 프리랜서 — 내 주문만(목록 강제 거르기와 같은 연결 표 조건).
        scope = own_order_filters(freelancer) if freelancer is not None else []
        orders = foms_db.query(Order).filter(
            Order.active_filter(),
            *scope,
            or_(
                Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
                structured_customer_name.ilike(search_term),  # perf-ok: ix_orders_sd_customer_name_trgm
            ),
        ).order_by(Order.created_at.desc()).limit(50).all()
        needle = _normalize_for_search(customer_name).lower()
        orders_list = []
        for order in orders:
            payload = _build_order_match_payload(order)
            display_name = _normalize_for_search(payload.get('customer_name')).lower()
            if needle not in display_name:
                continue
            orders_list.append(payload)
        return jsonify({'success': True, 'orders': orders_list, 'count': len(orders_list)})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_match_order": api_wdcalculator_match_order,
    "wdcalculator.api_wdcalculator_unmatch_order": api_wdcalculator_unmatch_order,
    "wdcalculator.api_wdcalculator_get_order_estimates": api_wdcalculator_get_order_estimates,
    "wdcalculator.api_wdcalculator_search_orders": api_wdcalculator_search_orders,
}
