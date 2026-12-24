"""주문 문서(`structured_data`)를 읽고 쓰는 길.

쓸 때는 `execute_order_mutation` 이 주문을 잠그고 버전을 올리며, 그 안에서 `editing` 으로 고친다.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_display import (
    _ensure_dict as read_doc,
    _erp_coerce_item_price_krw as item_price,
    erp_deposit_amount_from_structured as deposit_amount,
    erp_shipping_price_from_structured as shipping_price,
)
from foms.services.orders.revision import (
    RevisionError,
    execute_order_mutation,
    lock_order_row,
)
from models import Order

__all__ = [
    "RevisionError",
    "deposit_amount",
    "editing",
    "execute_order_mutation",
    "item_price",
    "lock_order_row",
    "read_doc",
    "shipping_price",
]


@contextmanager
def editing(order: Order) -> Iterator[dict[str, Any]]:
    """주문 문서의 사본을 내주고, 고치기가 끝나면 주문에 다시 넣는다.

    고치다가 오류가 나면 주문은 그대로다. 블록 안에서 `return` 해도 사본은 주문에 들어가므로,
    고칠지 말지는 들어오기 전에 정한다. 저장(commit)은 부른 쪽이 한다.
    """
    doc = copy.deepcopy(read_doc(order.structured_data))
    yield doc
    order.structured_data = doc
    flag_modified(order, "structured_data")
