"""AS 를 저장하기 전에 읽는 주문."""

from __future__ import annotations

from typing import Optional

from foms.core.db import get_db
from models import Order


def find_order(order_id: int) -> Optional[Order]:
    """주문 하나. 없으면 None 이고, 지운 주문도 그대로 준다."""
    return get_db().get(Order, order_id)
