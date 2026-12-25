"""견적을 저장하고 찾고 열고 지우는 주소."""

import logging

from flask import jsonify, request, session

from foms.areas.estimate.queries.estimates import _build_estimate_multi_field_filter
from foms.areas.estimate.routes.answers import _not_found
from foms.areas.estimate.service.freelancer import (
    ORDER_NOT_FOUND_MSG,
    can_read_estimate,
    can_use_order,
    can_write_estimate,
    current_freelancer,
    readable_estimate_ids,
    remember_created,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.web.auth import log_access
from models import Order
from wdcalculator_db import get_wdcalculator_db
from wdcalculator_models import Estimate, EstimateHistory

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_save_estimate():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '요청 데이터가 없습니다.'})
        estimate_id = data.get('estimate_id')
        order_id = data.get('order_id')
        customer_name = (data.get('customer_name') or '').strip()
        estimate_data = data.get('estimate_data', {})
        if not customer_name:
            return jsonify({'success': False, 'message': '고객명을 입력해주세요.'})
        if not estimate_data:
            return jsonify({'success': False, 'message': '견적 데이터가 없습니다.'})
        db = get_wdcalculator_db()
        freelancer = current_freelancer()
        if order_id:
            try:
                order_id = int(order_id)
            except (TypeError, ValueError):
                return jsonify({'success': False, 'message': '주문 ID가 올바르지 않습니다.'})
            if freelancer is not None and not can_use_order(freelancer, order_id):
                return _not_found(ORDER_NOT_FOUND_MSG)
            foms_db = get_db()
            order = foms_db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
            if not order:
                return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'})
        if estimate_id:
            if freelancer is not None and not can_write_estimate(db, freelancer, estimate_id):
                return _not_found('수정할 견적을 찾을 수 없습니다.')
            estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
            if not estimate:
                return jsonify({'success': False, 'message': '수정할 견적을 찾을 수 없습니다.'})
            try:
                db.add(EstimateHistory(estimate_id=estimate.id, estimate_data=estimate.estimate_data))
            except Exception:
                logger.warning("[wdcalculator-save] history snapshot 실패(계속 진행)", exc_info=True)
            estimate.customer_name = customer_name
            estimate.estimate_data = estimate_data
            message = '견적이 수정되었습니다.'
        else:
            estimate = Estimate(customer_name=customer_name, estimate_data=estimate_data)
            db.add(estimate)
            message = '견적이 저장되었습니다.'
        matched = False
        db.commit()
        if freelancer is not None and not estimate_id:
            remember_created(freelancer, estimate.id)
        log_access(
            describe_action("ESTIMATE_SAVED", target_label=f"견적 #{estimate.id}",
                            note=customer_name),
            session.get('user_id'),
            action="ESTIMATE_SAVED", target_type="wdc_estimate", target_id=int(estimate.id),
            detail={"estimate_id": int(estimate.id), "order_id": order_id},
        )
        return jsonify({
            'success': True,
            'message': message,
            'estimate_id': estimate.id,
            'matched': matched,
            'order_id': order_id,
        })
    except Exception:
        db = get_wdcalculator_db()
        db.rollback()
        logger.exception("WDC 견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_search_estimates():
    try:
        # 하위호환: customer_name = 멀티필드 q (고객명·금액·제품·id)
        search_q = (request.args.get('customer_name') or request.args.get('q') or '').strip()
        db = get_wdcalculator_db()
        query = db.query(Estimate)
        freelancer = current_freelancer()
        if freelancer is not None:  # 켜진 프리랜서 — 내 견적만(freelancer_estimates)
            visible = readable_estimate_ids(db, freelancer)
            if not visible:
                return jsonify({'success': True, 'estimates': [], 'count': 0})
            query = query.filter(Estimate.id.in_(sorted(visible)))
        predicate = _build_estimate_multi_field_filter(search_q)
        if predicate is not None:
            query = query.filter(predicate)
        estimates = query.order_by(Estimate.created_at.desc()).limit(50).all()
        return jsonify({'success': True, 'estimates': [e.to_dict() for e in estimates], 'count': len(estimates)})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_estimate(estimate_id):
    try:
        db = get_wdcalculator_db()
        freelancer = current_freelancer()
        if freelancer is not None:  # 켜진 프리랜서 — 열기는 내 견적, 지우기는 모두 내 주문에 이은 견적만
            allowed = can_write_estimate if request.method == 'DELETE' else can_read_estimate
            if not allowed(db, freelancer, estimate_id):
                return _not_found('견적을 찾을 수 없습니다.')
        estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
        if not estimate:
            return jsonify({'success': False, 'message': '견적을 찾을 수 없습니다.'})
        if request.method == 'DELETE':
            db.delete(estimate)
            db.commit()
            log_access(
                describe_action("ESTIMATE_DELETED", target_label=f"견적 #{estimate_id}"),
                session.get('user_id'),
                action="ESTIMATE_DELETED", target_type="wdc_estimate",
                target_id=int(estimate_id), detail={"estimate_id": int(estimate_id)},
            )
            return jsonify({'success': True, 'message': '견적이 삭제되었습니다.'})
        return jsonify({'success': True, 'estimate': estimate.to_dict()})
    except Exception:
        db = get_wdcalculator_db()
        db.rollback()
        logger.exception("WDC 견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_save_estimate": api_wdcalculator_save_estimate,
    "wdcalculator.api_wdcalculator_search_estimates": api_wdcalculator_search_estimates,
    "wdcalculator.api_wdcalculator_estimate": api_wdcalculator_estimate,
}
