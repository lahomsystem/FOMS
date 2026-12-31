"""휴대폰 새 주문은 금액 칸에 적은 글을 그대로 저장한다. 견적서는 그 글에서도 금액을 읽어야 한다.

주문 금액 합계는 숫자만 골라 읽는다. 견적서도 같은 규칙으로 읽어야 두 금액이 같다.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services import estimate_service
from models import User

TYPED = [("1,200,000", 1200000), ("1200000원", 1200000), (" 850,000 원 ", 850000), ("협의", 0), ("미정", 0)]
AS_BEFORE = [(None, 0), ("", 0), ("250000", 250000), (500000, 500000), (990.7, 990), (-3000, -3000)]


def _estimate(item: dict[str, Any]) -> dict[str, Any]:
    order = SimpleNamespace(structured_data={"items": [item]}, customer_name="홍길동", phone="010-0000-0000",
                            address="서울", manager_name="")
    return estimate_service.extract_estimate_data_from_order(order)


@pytest.mark.parametrize(("typed", "amount"), TYPED + AS_BEFORE)
def test_estimate_reads_the_price_as_typed(typed: Any, amount: int) -> None:
    estimate = _estimate({"product_name": "붙박이장", "price": typed, "quantity": 2})
    line = estimate["items"][0]
    assert (line["unit_price"], line["quantity"], line["amount"]) == (amount, 2, amount * 2)
    assert estimate["total_amount"] == amount * 2


def _sales_person(client: Any) -> None:
    user = User(username=f"est_{uuid.uuid4().hex[:8]}", password=generate_password_hash("pw"), role="ADMIN",
                team="CS", name="관리자", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess.update(user_id=user.id, username=user.username, role=user.role)


def test_estimate_opens_for_an_order_taken_on_the_phone(client: Any, app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """휴대폰에서 넣은 주문의 견적서를 열면 주문 합계와 같은 금액이 나온다."""
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "true")
    _sales_person(client)
    key = f"typed-price-{uuid.uuid4().hex}"
    data = {"customer_name": "홍길동", "phone": "010-0000-0000", "address": "서울시 강남구",
            "items": [{"product_name": "붙박이장", "price": "1,200,000원"}, {"product_name": "신발장", "price": "협의"}]}
    saved = client.put("/api/erp/order-draft",
                       json={"draft_key": key, "step": 4, "payload": {"schema_version": 1, "step": 4, "data": data}})
    assert saved.status_code == 200, saved.get_json()
    sent = client.post("/api/erp/order-draft/submit", json={"draft_key": key})
    assert sent.status_code == 200, sent.get_json()

    answer = client.get(f"/api/orders/{sent.get_json()['data']['order_id']}/estimate-preview")

    assert answer.status_code == 200, answer.get_json()
    estimate = answer.get_json()["data"]
    assert [line["unit_price"] for line in estimate["items"]] == [1200000, 0]
    assert estimate["total_amount"] == 1200000
