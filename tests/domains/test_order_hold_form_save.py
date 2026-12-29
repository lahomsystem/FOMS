"""보류하기 전에 열어 둔 주문서로 저장해도 보류가 그대로 남는지 본다."""
from __future__ import annotations

import copy
from typing import Any, Callable, Optional

import pytest

from db import db_session
from foms.api.erp_orders_structured import _pin_form_stage_to_server
from foms.areas.order_save.queries.preserve import pin_form_stage_to_server
from models import Order
from tests.support.session_login import login_new_user

HELD = {"active": True, "held_at": "2026-12-29T10:00:00", "held_by": 1, "reason": "자재가 안 들어옴"}
FREE = {"active": False, "released_at": "2026-12-29T11:00:00"}


@pytest.mark.parametrize("pin", [_pin_form_stage_to_server, pin_form_stage_to_server], ids=["옛 코드", "새 코드"])
@pytest.mark.parametrize(
    ("server", "screen"), [(HELD, None), (HELD, FREE), (FREE, HELD), (None, HELD)],
    ids=["그사이 걸림", "그사이 다시 걸림", "그사이 풀림", "없는 보류를 보냄"])
def test_form_never_changes_hold(pin: Callable[[dict, dict], None], server: Optional[dict], screen: Optional[dict]) -> None:
    """폼이 무엇을 보내든 저장되는 보류는 서버에 있던 값이다."""
    def doc(hold: Optional[dict]) -> dict[str, Any]:
        return {"workflow": {"stage": "PRODUCTION", **({"hold": copy.deepcopy(hold)} if hold else {})}}

    saved = doc(screen)
    pin(doc(server), saved)
    assert saved["workflow"].get("hold") == server


def test_stale_order_form_keeps_release(client: Any) -> None:
    """보류 중일 때 열어 둔 주문서를, 보류를 푼 뒤에 저장해도 다시 걸리지 않는다."""
    login_new_user(client, "hold_stale", name_suffix="", returns="user")
    doc = {
        "workflow": {"stage": "RECEIVED", "hold": FREE}, "flags": {"urgent": False}, "assignments": {},
        "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}}, "items": [{"product_name": "붙박이장"}],
        "site": {"address_full": "가상구 시험로 1", "address_main": "가상구 시험로 1", "address_detail": ""}}
    order = Order(received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000", address="가상구 시험로 1",
                  product="붙박이장", status="RECEIVED", is_erp_order=True, structured_data=doc)
    db_session.add(order)
    db_session.commit()
    order_id = order.id
    stale = copy.deepcopy(doc)
    stale["workflow"]["hold"] = HELD
    answer = client.put(f"/api/orders/{order_id}/structured", json={"structured_data": stale, "structured_schema_version": 1})
    assert answer.status_code == 200, answer.get_json()
    db_session.expire_all()
    assert db_session.get(Order, order_id).structured_data["workflow"]["hold"] == FREE
