"""보류를 푼다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Dict, Optional

from foms.areas.order_rules.service.state_axes import legacy_status_projection, read_hold, read_state_axes
from foms.areas.order_rules.service.transition_commands import apply_hold
from foms.services.datetime_kst import now_utc_naive


def release_hold_axis_in_sd(sd: Dict[str, Any], order: Any, *, actor_user_id: Any,
                            now: Optional[datetime.datetime] = None) -> bool:
    """``sd`` 에 보류가 걸려 있으면 푼다.

    걸렸는지는 :func:`read_hold` 로 본다. ``workflow.hold`` 가 있으면 그 ``active``, 없으면 옛
    ``order.status == ON_HOLD`` 다. 이미 풀려 있으면 아무것도 쓰지 않는다.

    :return: 이번에 풀었으면 True. 부르는 쪽은 ``sd`` 를 주문에 다시 넣은 뒤 :func:`reproject_legacy_status` 를 부른다.
    """
    if read_hold(SimpleNamespace(structured_data=sd, status=getattr(order, "status", None))) != "HELD":
        return False
    apply_hold(sd, order, "NONE", actor_user_id=actor_user_id, now=now or now_utc_naive(), reason=None)
    return True


def reproject_legacy_status(order: Any) -> None:
    """주문에 다시 넣은 ``structured_data`` 의 축에서 옛 ``order.status`` 를 다시 계산한다(엔진 ``transition_order`` 와 같은 식)."""
    projection = legacy_status_projection(read_state_axes(order))
    if projection:
        order.status = projection
