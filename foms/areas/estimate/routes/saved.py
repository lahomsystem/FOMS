"""견적을 저장하고 찾고 열고 지우는 주소."""
from __future__ import annotations

from typing import Any

from flask import jsonify, request

from foms.areas.estimate.queries.estimates import find_estimate, search_estimates
from foms.areas.estimate.routes.answers import answered, record
from foms.areas.estimate.routes.freelancer import current_freelancer, remember_created
from foms.areas.estimate.service.freelancer import ESTIMATE_NOT_FOUND
from foms.areas.estimate.service.refusal import EstimateRefusedError
from foms.areas.estimate.service.save import delete_estimate, save_estimate
from foms.core.auth import login_required


@login_required
@answered("WDC 견적 요청 처리 실패")
def api_wdcalculator_save_estimate() -> Any:
    """견적을 새로 저장하거나 고친다. 주문에 잇는 일은 따로 한다."""
    freelancer = current_freelancer()
    saved = save_estimate(request.get_json(), freelancer)
    estimate_id = saved.estimate.id
    if freelancer and saved.is_new:
        remember_created(freelancer, estimate_id)
    record("ESTIMATE_SAVED", f"견적 #{estimate_id}", note=saved.estimate.customer_name,
           target=("wdc_estimate", estimate_id), detail={"estimate_id": estimate_id, "order_id": saved.order_id})
    return jsonify({
        "success": True,
        "message": "견적이 저장되었습니다." if saved.is_new else "견적이 수정되었습니다.",
        "estimate_id": estimate_id,
        "matched": False,
        "order_id": saved.order_id,
    })


@login_required
@answered("WDC 설정/견적 요청 처리 실패")
def api_wdcalculator_search_estimates() -> Any:
    """저장한 견적을 고객명 · 번호 · 금액 · 제품으로 찾는다. 찾을 글이 없으면 최근 것을 준다."""
    text = (request.args.get("customer_name") or request.args.get("q") or "").strip()
    freelancer = current_freelancer()
    found = search_estimates(text, freelancer.readable_estimates() if freelancer else None)
    return jsonify({"success": True, "estimates": [estimate.to_dict() for estimate in found], "count": len(found)})


@login_required
@answered("WDC 견적 요청 처리 실패")
def api_wdcalculator_estimate(estimate_id: int) -> Any:
    """견적 하나를 열거나 지운다."""
    freelancer = current_freelancer()
    if request.method == "DELETE":
        delete_estimate(estimate_id, freelancer)
        record("ESTIMATE_DELETED", f"견적 #{estimate_id}", target=("wdc_estimate", estimate_id),
               detail={"estimate_id": estimate_id})
        return jsonify({"success": True, "message": "견적이 삭제되었습니다."})
    if freelancer:
        freelancer.check_reading(estimate_id)
    estimate = find_estimate(estimate_id)
    if not estimate:
        raise EstimateRefusedError(ESTIMATE_NOT_FOUND)
    return jsonify({"success": True, "estimate": estimate.to_dict()})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_save_estimate": api_wdcalculator_save_estimate,
    "wdcalculator.api_wdcalculator_search_estimates": api_wdcalculator_search_estimates,
    "wdcalculator.api_wdcalculator_estimate": api_wdcalculator_estimate,
}
