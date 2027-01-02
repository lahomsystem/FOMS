"""품목이 없거나 품목 이름이 비었을 때 달력 글이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.orders import calendar as old
from foms.areas.order_lookup.service import calendar as new


@pytest.mark.parametrize("items", [None, [], [{}], [{"product_name": ""}, {"name": "신발장"}], [{"name": "신발장"}]])
def test_overrides(items: Any) -> None:
    order = SimpleNamespace(is_erp_order=True, structured_data={"items": items})
    values = {"customer_name": "홍길동", "phone": "010-0000-0000", "address": "서울", "product": "장",
              "measurement_date": None, "measurement_time": None, "scheduled_date": None}
    was = old._apply_erp_order_display_overrides(order, **values)
    now = new._apply_erp_order_display_overrides(order, **values)
    assert now == was
    assert now[3] == ("신발장" if items == [{"name": "신발장"}] else "장")
