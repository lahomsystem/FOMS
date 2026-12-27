"""견적과 주문을 이은 줄을 읽는다."""
from __future__ import annotations

from typing import Any, Collection

from foms.core.db import get_estimate_db
from wdcalculator_models import Estimate, EstimateOrderMatch


def orders_of_estimate(estimate_id: int) -> set[int]:
    """견적 하나를 이은 주문 번호."""
    return _numbers(EstimateOrderMatch.order_id, EstimateOrderMatch.estimate_id == estimate_id)


def estimates_of_orders(order_ids: Collection[int]) -> frozenset[int]:
    """주문들에 이은 견적 번호."""
    if not order_ids:
        return frozenset()
    return frozenset(_numbers(EstimateOrderMatch.estimate_id, EstimateOrderMatch.order_id.in_(sorted(order_ids))))


def matched_among(estimate_ids: Collection[int]) -> frozenset[int]:
    """이 견적들 가운데 이미 어느 주문에든 이은 것."""
    if not estimate_ids:
        return frozenset()
    return frozenset(_numbers(EstimateOrderMatch.estimate_id, EstimateOrderMatch.estimate_id.in_(sorted(estimate_ids))))


def find_match(estimate_id: Any, order_id: Any) -> EstimateOrderMatch | None:
    """견적과 주문을 이은 줄. 안 이었으면 None 이다."""
    return get_estimate_db().query(EstimateOrderMatch).filter(
        EstimateOrderMatch.estimate_id == estimate_id, EstimateOrderMatch.order_id == order_id).first()


def matches_of_order(order_id: Any) -> list[EstimateOrderMatch]:
    """주문 하나에 이은 줄 모두."""
    return get_estimate_db().query(EstimateOrderMatch).filter(EstimateOrderMatch.order_id == order_id).all()


def estimates_of_order(order_id: int) -> list[Estimate]:
    """주문 하나에 이은 견적을 이은 차례대로 준다. 지워진 견적은 뺀다."""
    numbers = [match.estimate_id for match in matches_of_order(order_id)]
    if not numbers:
        return []
    found = {row.id: row for row in get_estimate_db().query(Estimate).filter(Estimate.id.in_(numbers))}
    return [found[number] for number in numbers if number in found]


def _numbers(column: Any, condition: Any) -> set[int]:
    return {int(number) for number, in get_estimate_db().query(column).filter(condition) if number is not None}
