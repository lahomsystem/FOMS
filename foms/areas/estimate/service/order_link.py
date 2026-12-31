"""견적을 주문에 잇고 끊는다."""
from __future__ import annotations

import copy
import logging
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.estimate.queries.estimates import find_estimate
from foms.areas.estimate.queries.matches import find_match, matches_of_order
from foms.areas.estimate.queries.orders import find_order
from foms.areas.estimate.service.freelancer import ESTIMATE_NOT_FOUND, Freelancer
from foms.areas.estimate.service.refusal import EstimateRefusedError
from foms.core.db import get_db, get_estimate_db
from models import Order
from wdcalculator_models import EstimateOrderMatch

logger = logging.getLogger("foms.api.wdcalculator.blueprint")
_ORDER_NOT_FOUND = "주문을 찾을 수 없습니다."


def match_order(estimate_id: Any, order_id: Any, freelancer: Freelancer | None) -> int:
    """견적을 주문에 잇고 이은 줄의 번호를 준다.

    Raises:
        EstimateRefusedError: 번호가 빠졌거나, 찾지 못했거나, 이미 이었을 때.
    """
    if not estimate_id or not order_id:
        raise EstimateRefusedError("견적 ID와 주문 ID가 필요합니다.")
    if freelancer:
        freelancer.check_order(order_id)
        freelancer.check_reading(estimate_id)
    if not find_estimate(estimate_id):
        raise EstimateRefusedError(ESTIMATE_NOT_FOUND)
    if not find_order(order_id):
        raise EstimateRefusedError(_ORDER_NOT_FOUND)
    if find_match(estimate_id, order_id):
        raise EstimateRefusedError("이미 매칭된 주문입니다.")
    match = EstimateOrderMatch(estimate_id=estimate_id, order_id=order_id)
    get_estimate_db().add(match)
    get_estimate_db().flush()
    number = match.id
    get_estimate_db().commit()
    return number


def unmatch_order(estimate_id: Any, order_id: Any, freelancer: Freelancer | None) -> int:
    """이은 줄을 지우고 지운 수를 준다. 견적 번호가 없으면 그 주문에 이은 것을 모두 끊는다. 견적은 지우지 않는다.

    Raises:
        EstimateRefusedError: 주문 번호가 빠졌거나, 주문이나 이은 줄을 찾지 못했을 때.
    """
    if not order_id:
        raise EstimateRefusedError("주문 ID가 필요합니다.")
    if freelancer:
        freelancer.check_order(order_id)
    order = find_order(order_id)
    if not order:
        raise EstimateRefusedError(_ORDER_NOT_FOUND)
    matches = [find_match(estimate_id, order_id)] if estimate_id else matches_of_order(order_id)
    if None in matches:
        raise EstimateRefusedError("매칭된 견적을 찾을 수 없습니다.")
    for match in matches:
        get_estimate_db().delete(match)
    get_estimate_db().commit()
    try:
        _forget_estimate(order, estimate_id or None)
    except Exception:
        # 두 DB 를 한꺼번에 되돌릴 수 없다. 이은 줄은 이미 지웠으니 끊었다고 답한다.
        logger.warning("[unmatch-order] meta.wdc_estimate_id 제거 실패(계속 진행)", exc_info=True)
    return len(matches)


def _forget_estimate(order: Order, estimate_id: Any) -> None:
    """주문 문서에 적어 둔 견적 번호를 지운다. `estimate_id` 를 주면 그 번호일 때만 지운다."""
    # 주문을 읽은 뒤에 다른 사람이 저장했을 수 있다. 옛 문서로 덮어쓰지 않게 잠그고 다시 읽는다.
    get_db().refresh(order, with_for_update=True)
    document = copy.deepcopy(order.structured_data or {})
    meta = document.get("meta")
    linked = meta.get("wdc_estimate_id") if isinstance(meta, dict) else None
    if linked is None or (estimate_id is not None and linked != estimate_id):
        return
    del meta["wdc_estimate_id"]
    order.structured_data = document
    flag_modified(order, "structured_data")
    get_db().commit()
