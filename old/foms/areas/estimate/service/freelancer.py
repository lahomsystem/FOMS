"""프리랜서가 볼 수 있는 견적과 주문을 가린다. 직원은 이 규칙을 거치지 않는다."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from foms.areas.estimate.queries.matches import estimates_of_orders, matched_among, orders_of_estimate
from foms.areas.estimate.service.refusal import HiddenFromFreelancerError
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, freelancer_order_ids
from foms.services.auth.freelancer_orders import freelancer_can_access_order
from foms.services.auth.freelancer_scope import FREELANCER_ORDER_NOT_FOUND_MSG

ESTIMATE_NOT_FOUND = "견적을 찾을 수 없습니다."


@dataclass(frozen=True)
class Freelancer:
    """켜진 프리랜서 한 사람. `created` 는 이 로그인에서 만든 견적 번호다."""

    user: Any
    created: frozenset[int] = field(default_factory=frozenset)

    def check_order(self, order_id: Any) -> None:
        """내 주문인지 본다.

        Raises:
            HiddenFromFreelancerError: 남의 주문이거나 없는 주문일 때.
        """
        if not freelancer_can_access_order(get_db(), self.user, order_id):
            raise HiddenFromFreelancerError(FREELANCER_ORDER_NOT_FOUND_MSG)

    def check_reading(self, estimate_id: Any) -> None:
        """열거나 주문에 이을 수 있는 견적인지 본다. 이은 주문 가운데 하나라도 내 것이면 된다.

        Raises:
            HiddenFromFreelancerError: 볼 수 없는 견적일 때.
        """
        if not self._may(estimate_id, every=False):
            raise HiddenFromFreelancerError(ESTIMATE_NOT_FOUND)

    def check_writing(self, estimate_id: Any, message: str = ESTIMATE_NOT_FOUND) -> None:
        """고치거나 지울 수 있는 견적인지 본다. 이은 주문이 모두 내 것이어야 한다.

        Raises:
            HiddenFromFreelancerError: 고칠 수 없는 견적일 때.
        """
        if not self._may(estimate_id, every=True):
            raise HiddenFromFreelancerError(message)

    def readable_estimates(self) -> frozenset[int]:
        """찾기 목록에 보일 견적. 내 주문에 이은 것과, 이 로그인에서 만들어 아직 아무 주문에도 안 이은 것이다."""
        return estimates_of_orders(freelancer_order_ids(self.user)) | (self.created - matched_among(self.created))

    def order_filters(self) -> list[Any]:
        """주문 찾기에 더할 '내 주문만' 조건."""
        return freelancer_mine_sql_filter(self.user)

    def _may(self, estimate_id: Any, *, every: bool) -> bool:
        """아직 아무 주문에도 안 이은 견적은 이 로그인에서 내가 만든 것만 된다."""
        number = positive_number(estimate_id)
        if number is None:
            return False
        orders = orders_of_estimate(number)
        if not orders:
            return number in self.created
        mine = (freelancer_can_access_order(get_db(), self.user, order_id) for order_id in sorted(orders))
        return all(mine) if every else any(mine)


def positive_number(value: Any) -> int | None:
    """1 이상인 정수로 읽는다. 아니면 None 이다."""
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number > 0 else None
