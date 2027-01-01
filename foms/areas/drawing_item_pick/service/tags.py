"""도면 카드에 적을 제품 이름과, 고를 수 있는 사람."""

from __future__ import annotations

from typing import Any, Optional

from foms.core.auth import current_user
from foms.services.auth.freelancer_scope import is_freelancer_user
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, user_can_read_order
from foms.services.orders.state_axes import read_main_stage

POLICY_ID = "DRAWING_ITEM_PICK"

#: 아직 도면을 보고 일하는 단계. 끝난 주문의 옛 도면에는 '제품 미정'을 띄우지 않는다.
_WORKING_STAGES = frozenset({"DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION"})


def can_pick(user: Any, order: Any) -> bool:
    """이 사람이 이 주문의 도면 제품을 고를 수 있는지."""
    if user is None or is_freelancer_user(user):
        return False
    return evaluate_policy(POLICY_REGISTRY[POLICY_ID], user).allowed and user_can_read_order(user, order)


def drawing_item_tags(order: Any, item_link: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """도면마다 적을 제품. 제품이 하나뿐이거나 끝난 주문이면 ``None`` 이라 아무것도 적지 않는다.

    ``item_link`` 는 전달 창이 읽는 값과 같다. ``names`` 의 key 는 도면 key 이고, 이름이 비었으면 제품을 모르는 도면이다.
    """
    if not item_link or read_main_stage(order) not in _WORKING_STAGES:
        return None
    name_of = {item["ref"]: item["name"] for item in item_link["items"]}
    return {
        "names": {key: ", ".join(name_of[ref] for ref in refs) for key, refs in item_link["files"].items()},
        "can_pick": can_pick(current_user(), order),
    }
