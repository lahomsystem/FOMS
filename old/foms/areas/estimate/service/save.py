"""견적을 저장하고 지운다."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.estimate.queries.estimates import find_estimate
from foms.areas.estimate.queries.orders import find_order
from foms.areas.estimate.service.freelancer import ESTIMATE_NOT_FOUND, Freelancer
from foms.areas.estimate.service.refusal import EstimateRefusedError
from foms.core.db import get_estimate_db
from wdcalculator_models import Estimate, EstimateHistory

_NOTHING_TO_EDIT = "수정할 견적을 찾을 수 없습니다."


@dataclass(frozen=True)
class SavedEstimate:
    """저장한 결과. `order_id` 는 보낸 주문 번호이고, 견적을 주문에 잇지는 않는다."""

    estimate: Estimate
    is_new: bool
    order_id: Any
    customer_name: str


def save_estimate(sent: dict[str, Any] | None, freelancer: Freelancer | None) -> SavedEstimate:
    """견적을 새로 만들거나 고친다. 고칠 때는 고치기 전 내용을 이력에 남긴다.

    견적 내용은 화면이 보낸 그대로 둔다. 화면이 다시 열어 읽는 값이라 서버가 다듬으면 옛 견적이 달라진다.

    Raises:
        EstimateRefusedError: 값이 모자라거나, 주문이나 견적을 찾지 못했을 때.
    """
    if not sent:
        raise EstimateRefusedError("요청 데이터가 없습니다.")
    customer_name, estimate_data = (sent.get("customer_name") or "").strip(), sent.get("estimate_data")
    if not customer_name:
        raise EstimateRefusedError("고객명을 입력해주세요.")
    if not estimate_data:
        raise EstimateRefusedError("견적 데이터가 없습니다.")
    order_id, estimate_id = _checked_order(sent.get("order_id"), freelancer), sent.get("estimate_id")
    if estimate_id:
        estimate = _estimate_to_edit(estimate_id, freelancer)
        get_estimate_db().add(EstimateHistory(estimate_id=estimate.id, estimate_data=estimate.estimate_data))
        estimate.customer_name, estimate.estimate_data = customer_name, estimate_data
    else:
        estimate = Estimate(customer_name=customer_name, estimate_data=estimate_data)
        get_estimate_db().add(estimate)
    get_estimate_db().commit()
    return SavedEstimate(estimate, not estimate_id, order_id, customer_name)


def delete_estimate(estimate_id: int, freelancer: Freelancer | None) -> None:
    """견적을 지운다. 이력과 주문에 이은 줄도 함께 지워진다."""
    if freelancer:
        freelancer.check_writing(estimate_id)
    estimate = find_estimate(estimate_id)
    if not estimate:
        raise EstimateRefusedError(ESTIMATE_NOT_FOUND)
    get_estimate_db().delete(estimate)
    get_estimate_db().commit()


def _checked_order(order_id: Any, freelancer: Freelancer | None) -> Any:
    """주문 번호를 보냈으면 그런 주문이 있는지 본다."""
    if not order_id:
        return order_id
    try:
        number = int(order_id)
    except (TypeError, ValueError):
        raise EstimateRefusedError("주문 ID가 올바르지 않습니다.") from None
    if freelancer:
        freelancer.check_order(number)
    if not find_order(number):
        raise EstimateRefusedError("주문을 찾을 수 없습니다.")
    return number


def _estimate_to_edit(estimate_id: Any, freelancer: Freelancer | None) -> Estimate:
    if freelancer:
        freelancer.check_writing(estimate_id, _NOTHING_TO_EDIT)
    estimate = find_estimate(estimate_id)
    if not estimate:
        raise EstimateRefusedError(_NOTHING_TO_EDIT)
    return estimate
