"""보류를 푼다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Dict, Optional

from foms.areas.order_rules.service.state_axes import legacy_status_projection, read_hold, read_state_axes
from foms.areas.order_rules.service.transition_commands import _apply_hold
from foms.services.datetime_kst import now_utc_naive


def release_hold_axis_in_sd(sd: Dict[str, Any], order: Any, *, actor_user_id: Any,
                            now: Optional[datetime.datetime] = None) -> bool:
    """``sd``(부르는 쪽 작업 사본)의 정본 보류 축이 걸려 있으면 엔진 쓰개로 푼다.

    걸림 판정은 엔진과 같은 :func:`read_hold` — ``workflow.hold`` 가 있으면 그 ``active``, 없으면 옛 ``order.status == ON_HOLD``.
    보류 축이 이미 풀려 있으면(생산 배지만 있던 옛 보류 포함) 아무것도 쓰지 않는다.

    Returns:
        이번에 풀었으면 True — 부르는 쪽은 ``sd`` 를 주문에 다시 넣은 뒤 :func:`reproject_legacy_status` 를 부른다.
    """
    if read_hold(SimpleNamespace(structured_data=sd, status=getattr(order, "status", None))) != "HELD":
        return False
    _apply_hold(sd, order, "NONE", actor_user_id=actor_user_id, now=now or now_utc_naive(), reason=None)
    return True


def reproject_legacy_status(order: Any) -> None:
    """주문에 다시 넣은 ``structured_data`` 의 축에서 옛 ``order.status`` 를 다시 계산한다(엔진 ``transition_order`` 와 같은 식)."""
    projection = legacy_status_projection(read_state_axes(order))
    if projection:
        order.status = projection
