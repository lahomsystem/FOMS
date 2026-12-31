"""PostgreSQL 두 연결 — 입금 확인은 같은 주문을 저장하는 중이면 끝나기를 기다렸다가 그 위에 적는다.

기다리지 않으면 먼저 읽어 둔 옛 문서를 통째로 다시 써서, 그사이 다른 사람이 적은 예약금과 할인이 옛 값으로 돌아간다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import threading
import time
from typing import Any

import pytest
from werkzeug.security import generate_password_hash

from models import Order, User
from tests.postgres._helpers import pg_session
from tests.support.pg_row_lock_race import final_state, hold_and_write, pg_app  # noqa: F401


def _seed(pg_engine: Any) -> tuple[int, dict[str, Any]]:
    """예약금 10만 원이 적힌 주문 하나와, 입금을 확인할 관리자의 로그인 값."""
    s = pg_session(pg_engine)
    try:
        admin = User(username=f"pay_{time.time_ns()}", password=generate_password_hash("pw"), role="ADMIN",
                     team="CS", name="관리자", is_active=True)
        order = Order(
            received_date="2026-12-31", customer_name="홍길동", phone="010-0000-0000", address="서울",
            product="붙박이장", status="RECEIVED", is_erp_order=True, erp_stage_code="RECEIVED",
            structured_data={
                "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}},
                "workflow": {"stage": "RECEIVED"},
                "payment": {"deposit": 100000, "discount": 0},
            },
        )
        s.add_all([admin, order])
        s.commit()
        return order.id, {"user_id": admin.id, "username": admin.username, "role": admin.role}
    finally:
        s.close()


def _confirm(app: Any, login: dict[str, Any], order_id: int, kind: str, out: dict[str, Any]) -> None:
    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(login)
    answer = client.post(f"/api/orders/{order_id}/payment-confirm", json={"type": kind, "confirmed": True})
    out["status"], out["json"] = answer.status_code, answer.get_json()


@pytest.mark.parametrize("kind", ["deposit", "balance"])
def test_confirming_payment_keeps_what_another_person_is_saving(pg_engine, pg_app, kind) -> None:  # noqa: F811
    order_id, login = _seed(pg_engine)
    out: dict[str, Any] = {}
    holding = threading.Event()

    def someone_saves(sd: dict[str, Any]) -> None:
        sd["payment"].update(deposit=300000, discount=50000)

    saving = threading.Thread(target=hold_and_write, args=(pg_engine, order_id, someone_saves, holding, None, out))
    saving.start()
    assert holding.wait(5.0)
    pressing = threading.Thread(target=_confirm, args=(pg_app, login, order_id, kind, out))
    pressing.start()
    pressing.join(20.0)
    saving.join(20.0)

    assert out.get("status") == 200, out
    assert out["blocked"], "입금 확인이 저장 중인 주문을 기다리지 않았다"
    payment = final_state(pg_engine, order_id)[0]["payment"]
    assert (payment["deposit"], payment["discount"]) == (300000, 50000), "방금 저장한 돈이 옛 값으로 돌아갔다"
    assert payment[f"{kind}_confirmed"] is True and payment[f"{kind}_confirmed_by"] == "관리자"
    assert (out["json"]["payment"]["deposit"], out["json"]["payment"]["discount"]) == (300000, 50000)
