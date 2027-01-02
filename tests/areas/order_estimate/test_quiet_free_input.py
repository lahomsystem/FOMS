"""적어 둔 추가 금액 칸이 0 이하이거나 글자일 때 자유 입력 줄로 셈한 견적이 옛 값과 같은지 본다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.order_estimate.service import from_order as new
from foms.services import estimate_service as old

CASES: list[dict[str, Any]] = [
    {"payment": {"free_input": "배송비 30,000\n사다리차 120000원"}, "totals": {"free_input_amount": 0}},
    {"payment": {"free_input": "배송비 30,000"}, "totals": {"free_input_amount": -5000}},
    {"payment": {"free_input": "배송비 30,000"}, "totals": {"free_input_amount": "글자"}},
    {"payments": {"free_input": {"value": "폐가구 5000"}}, "totals": {"free_input_amount": ""}},
]


@pytest.mark.parametrize("document", CASES)
def test_total_follows_the_written_lines(document: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old, new):
        monkeypatch.setattr(module, "resolve_manager_phone_from_measurement_settings", lambda _name: "")
    order = SimpleNamespace(structured_data=document, customer_name="홍길동", phone="010-0000-0000",
                            address=None, manager_name=None)
    was = old.extract_estimate_data_from_order(order)
    assert new.extract_estimate_data_from_order(order) == was
