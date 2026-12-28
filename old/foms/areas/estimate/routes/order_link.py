"""견적을 주문에 잇고 끊는 주소."""
from __future__ import annotations

from typing import Any

from flask import jsonify, request

from foms.areas.estimate.queries.matches import estimates_of_order
from foms.areas.estimate.queries.orders import find_order
from foms.areas.estimate.routes.answers import answered, record
from foms.areas.estimate.routes.freelancer import current_freelancer
from foms.areas.estimate.service.order_link import match_order, unmatch_order
from foms.areas.estimate.service.order_payload import matching_orders, order_payment
from foms.areas.estimate.service.refusal import EstimateRefusedError
from foms.core.auth import login_required


@login_required
@answered("WDC 견적-주문 매칭 처리 실패")
def api_wdcalculator_match_order() -> Any:
    """견적을 주문에 잇는다."""
    sent = request.get_json()
    estimate_id, order_id = sent.get("estimate_id"), sent.get("order_id")
    match_id = match_order(estimate_id, order_id, current_freelancer())
    record("ESTIMATE_ORDER_MATCHED", f"견적 #{estimate_id}", note=f"주문 #{order_id}",
           target=("order", int(order_id)), detail={"estimate_id": estimate_id, "order_id": order_id})
    return jsonify({"success": True, "message": "견적과 주문이 매칭되었습니다.", "match_id": match_id})


@login_required
@answered("WDC 견적 매칭 해제 처리 실패")
def api_wdcalculator_unmatch_order() -> Any:
    """견적과 주문을 끊는다."""
    sent = request.get_json() or {}
    order_id = sent.get("order_id")
    removed = unmatch_order(sent.get("estimate_id"), order_id, current_freelancer())
    record("ESTIMATE_ORDER_UNMATCHED", f"주문 #{order_id}", note=f"{removed}건 해제",
           target=("order", int(order_id)), detail={"order_id": order_id, "removed": removed})
    return jsonify({"success": True, "message": "견적 매칭이 해제되었습니다.", "removed": removed})


@login_required
@answered("주문 견적 조회 실패", "견적을 불러오는 중 오류가 발생했습니다.")
def api_wdcalculator_get_order_estimates(order_id: int) -> Any:
    """주문에 이은 견적과, 그 주문이 미리 낸 돈."""
    order = find_order(order_id)
    if not order:
        raise EstimateRefusedError("주문을 찾을 수 없습니다.")
    estimates, payment = [estimate.to_dict() for estimate in estimates_of_order(order_id)], order_payment(order)
    return jsonify({
        "success": True,
        "estimates": estimates,
        "count": len(estimates),
        "order_payment": payment,
        "order_payment_amount": payment["amount"],
        "order_payment_label": payment["label"],
    })


@login_required
@answered("WDC 설정/견적 요청 처리 실패")
def api_wdcalculator_search_orders() -> Any:
    """견적에 이을 주문을 고객명으로 찾는다."""
    name = (request.args.get("customer_name") or "").strip()
    if not name:
        raise EstimateRefusedError("고객명을 입력해주세요.")
    freelancer = current_freelancer()
    orders = matching_orders(name, freelancer.order_filters() if freelancer else [])
    return jsonify({"success": True, "orders": orders, "count": len(orders)})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_match_order": api_wdcalculator_match_order,
    "wdcalculator.api_wdcalculator_unmatch_order": api_wdcalculator_unmatch_order,
    "wdcalculator.api_wdcalculator_get_order_estimates": api_wdcalculator_get_order_estimates,
    "wdcalculator.api_wdcalculator_search_orders": api_wdcalculator_search_orders,
}
