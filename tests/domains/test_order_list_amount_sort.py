"""주문 목록의 금액순 — 금액이 숫자로 적힌 주문과 글로 적힌 주문이 함께 있어도 금액이 큰 것부터 놓는다.

PC 는 금액을 숫자로 저장하고, 휴대폰의 새 주문은 화면에 보이는 '1,200,000원' 을 그대로 저장한다.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from foms.web.orders.dashboard import _sort_dashboard_rows


def _row(number: int, *items: Any) -> dict[str, Any]:
    return {"_order": SimpleNamespace(id=number), "_sd": {"items": list(items)}}


def test_amounts_written_as_text_stand_among_the_numbers() -> None:
    rows = [
        _row(1, {"price": 900000}),
        _row(2, {"price": "1,200,000원"}),
        _row(3, {"price": "300,000"}, {"price": "₩ 700,000"}),
        _row(4, {"price": "1500000"}),
        _row(5, {"price": None, "amount": "1,100,000원"}),
        _row(6, {"price": "금액 미정"}),
    ]

    in_order = _sort_dashboard_rows(rows, "amount", "", "")

    assert [row["_order"].id for row in in_order] == [4, 2, 5, 3, 1, 6]
