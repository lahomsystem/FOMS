"""주문에 한 일을 기록에 남긴다."""

from __future__ import annotations

from typing import Any, Optional

from foms.core.records.order_context import order_audit_context
from foms.core.records.words import describe_order_action

__all__ = ["build_order_action_audit"]


def build_order_action_audit(
    order: Any,
    action: str,
    user_id: Any,
    note: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> tuple[str, Any, dict[str, Any]]:
    """주문에 한 일 하나의 기록을 만들어 ``(문장, 한 사람, 나머지 칸)`` 으로 돌려준다.

    여기서 바로 적지 않는 것은 적는 함수 ``log_access`` 가 로그인을 다루는 쪽에 있어서다. 부르는 쪽이
    ``log_access(문장, 한 사람, **나머지 칸)`` 으로 적고, 제 저장을 확정할 때 함께 저장한다.
    ``note`` 는 문장 뒤에 붙는 덧붙임이고, ``extra`` 는 ``detail`` 에 더 담을 값이다.
    """
    context = order_audit_context(order)
    message = describe_order_action(order_id=order.id, action=action, note=note, **context)
    fields = dict(
        auto_commit=False,
        action=action, target_type="order", target_id=int(order.id),
        detail={**(extra or {}), **context},
    )
    return message, user_id, fields
