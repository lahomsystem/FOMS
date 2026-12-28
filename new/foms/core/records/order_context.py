"""주문 기록에 함께 적을 주문 정보를 모은다.

주문이 나중에 지워져도 누구 건인지 알 수 있게 그때의 값을 적어 둔다. 고객 이름까지만 담고 연락처와 주소는 넣지 않는다.
"""

from __future__ import annotations

from typing import Any

__all__ = ["order_audit_context"]


def order_audit_context(order: Any) -> dict[str, Any]:
    """기록에 함께 적을 고객 이름과 주문의 갈래(``지방 주문`` 등)를 모은다. 주문이 없으면 이름은 ``None``.

    기록 문장을 만드는 데에도, ``security_logs.detail`` 에도 그대로 넘긴다.
    """
    if order is None:
        return {"customer_name": None, "order_type": "주문"}

    if getattr(order, "is_self_measurement", False):
        order_type = "자가실측 주문"
    elif getattr(order, "is_regional", False):
        order_type = "지방 주문"
    else:
        order_type = "주문"

    name = getattr(order, "customer_name", None)
    return {
        "customer_name": (name or None),
        "order_type": order_type,
    }
