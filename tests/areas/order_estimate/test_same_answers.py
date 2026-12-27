"""같은 주문을 옛 주소와 새 주소에서 열어 답을 글자까지 견준다."""
from __future__ import annotations

import re

import pytest

from db import db_session
from models import Order

ITEM = {"product_name": "붙박이장", "spec_rows": [{"w": 2400, "d": 600, "h": 2300}], "quantity": 2, "price": 150000}
DOCUMENTS = {
    "blank": None,
    "plain": {"items": [ITEM], "payment": {"deposit": "100,000", "discount": 5000, "free_input": "배송비 : 30,000"}},
    "factory2": {"items": [ITEM], "flags": {"factory2": True}, "parties": {"orderer": {"name": "라홈"}}},
    "factory2_word": {"flags": {"factory2": "on"}, "estimate_preview": {"manual_rows": [{"amount": "9,000", "affects_total": True}]}},
    "flags_not_a_dict": {"flags": "글"},
    "broken_quantity": {"items": [{**ITEM, "quantity": "두 개"}]},
}


def _order(document: dict | None) -> int:
    order = Order(customer_name="시험 손님", phone="010-0000-0000", address="서울", product="붙박이장",
                  received_date="2027-01-02", manager_name="시험 담당", structured_data=document)
    db_session.add(order)
    db_session.commit()
    return order.id


def _answer(response) -> tuple[int, str]:
    """오류 답에 붙는 번호는 부를 때마다 다르므로 뺀다."""
    return response.status_code, re.sub(r'"request_id": "\w+"', "", response.get_data(as_text=True))


@pytest.mark.parametrize("name", list(DOCUMENTS))
def test_same_answer(login, modes, name: str) -> None:
    path = f"/api/orders/{_order(DOCUMENTS[name])}/estimate-preview"
    old = login.get(path)
    assert old.status_code == (500 if name == "broken_quantity" else 200)
    modes["order_estimate"] = "all"
    new = login.get(path)
    assert _answer(new) == _answer(old)


def test_same_answer_without_order_or_login(login, client, modes) -> None:
    path = "/api/orders/999999/estimate-preview"
    old = login.get(path)
    modes["order_estimate"] = "all"
    new = login.get(path)
    assert old.status_code == 404
    assert (new.status_code, new.get_data()) == (404, old.get_data())
    with client.session_transaction() as session:
        session.clear()
    fresh = client.get(path)
    modes["order_estimate"] = "old"
    before = client.get(path)
    assert before.status_code != 404
    assert (fresh.status_code, fresh.get_data()) == (before.status_code, before.get_data())


def test_the_switch_really_changes_the_code(login, modes, monkeypatch) -> None:
    """견주기가 옛 코드끼리 견준 것이 아닌지 본다."""
    path = f"/api/orders/{_order(DOCUMENTS['plain'])}/estimate-preview"
    monkeypatch.setattr("foms.areas.order_estimate.routes.preview.ESTIMATE_LEGAL_NOTICE", "새 코드")
    assert login.get(path).get_json()["data"]["legal_notice"] != "새 코드"
    modes["order_estimate"] = "all"
    assert login.get(path).get_json()["data"]["legal_notice"] == "새 코드"
