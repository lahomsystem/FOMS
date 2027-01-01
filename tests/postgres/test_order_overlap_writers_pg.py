"""다른 사람이 주문을 저장하는 중에 임시 주문 AS 접수 · 일괄 보류 · 도면 재확인이 들어와도 값이 남는다."""

from __future__ import annotations

import datetime as dt
import threading
import time
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

import foms.web.orders.listing as listing_page
from models import Order, OrderAttachment, UploadTicket, User
from tests.postgres._helpers import pg_session
from tests.support.pg_row_lock_race import final_state, hold_and_write, pg_app  # noqa: F401
from tests.support.session_login import login_user

pytestmark = pytest.mark.postgres

OBJECT_KEY = "orders/blueprint/시험도면.png"
HELD_DOC = {"workflow": {"stage": "MEASURE", "hold": {"active": True, "reason": "자재 대기", "stage": "MEASURE"}}}


def _admin(session: Any) -> User:
    user = User(username=f"overlap_{time.time_ns()}", password="x", name="홍길동", role="ADMIN", team="CS", is_active=True)
    session.add(user)
    session.flush()
    return user


def _order(session: Any, status: str, doc: dict) -> Order:
    order = Order(
        customer_name="김철수", phone="010-0000-0000", address="시험 주소", product="붙박이장",
        received_date="2027-01-01", status=status, is_erp_order=True, structured_data=doc,
    )
    session.add(order)
    session.flush()
    return order


def _client(app: Any, admin: User):
    client = app.test_client()
    login_user(client, admin)
    return client


def _press_while_someone_saves(pg_engine: Any, order_id: int, press) -> dict:
    """남이 예약금을 적고 아직 커밋하지 않은 사이에 단추를 누른다. 끝난 뒤 남의 값이 남았는지 본다."""

    def deposit(doc: dict) -> None:
        doc["payment"] = {"deposit": 300000}

    out: dict = {}
    holding = threading.Event()
    saving = threading.Thread(target=hold_and_write, args=(pg_engine, order_id, deposit, holding, None, out))
    saving.start()
    assert holding.wait(5.0)
    pressing = threading.Thread(target=press)
    pressing.start()
    pressing.join(20.0)
    saving.join(20.0)
    assert out["blocked"], out
    doc, _version = final_state(pg_engine, order_id)
    assert (doc.get("payment") or {}).get("deposit") == 300000, doc
    return doc


def _held_orders(pg_engine: Any, count: int) -> tuple[User, list[int]]:
    with pg_session(pg_engine) as session:
        admin = _admin(session)
        ids = [_order(session, "ON_HOLD", HELD_DOC).id for _ in range(count)]
        session.commit()
        session.refresh(admin)
        session.expunge(admin)
    return admin, ids


def test_as_intake_on_draft_keeps_other_save(pg_engine, pg_app) -> None:  # noqa: F811
    with pg_session(pg_engine) as session:
        admin = _admin(session)
        order_id = _order(session, "RECEIVED", {"meta": {"draft": True}}).id
        session.commit()
        session.refresh(admin)
        session.expunge(admin)
    client = _client(pg_app, admin)
    answers: list = []

    def press() -> None:
        answers.append(client.post(
            f"/api/orders/{order_id}/as/register",
            json={"as_content": "문짝 흠집", "source_screen": "erp_construction_dashboard"},
        ))

    doc = _press_while_someone_saves(pg_engine, order_id, press)
    assert answers[0].status_code == 200, answers[0].get_json()
    assert doc["meta"]["draft"] is False


def test_bulk_status_on_held_order_keeps_other_save(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    admin, (order_id,) = _held_orders(pg_engine, 1)
    client = _client(pg_app, admin)
    answers: list = []

    def press() -> None:
        answers.append(client.post("/bulk_action", data={"action": "status_MEASURED", "selected_order": [order_id]}))

    doc = _press_while_someone_saves(pg_engine, order_id, press)
    assert answers[0].status_code == 302
    assert doc["workflow"]["hold"]["status_before"] == "MEASURED"


def test_bulk_status_holds_every_order_until_the_end(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    """첫 건을 고칠 때부터 마지막 건까지, 고른 주문을 전부 잠가 둔다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    admin, ids = _held_orders(pg_engine, 2)
    seen: list = []
    real = listing_page.stay_on_hold

    def probe(order: Any) -> None:
        for order_id in ids:
            with pg_engine.connect() as other:
                try:
                    other.execute(text("SELECT id FROM orders WHERE id=:id FOR UPDATE NOWAIT"), {"id": order_id})
                    seen.append((order_id, "free"))
                except OperationalError:
                    seen.append((order_id, "locked"))
                other.rollback()
        real(order)

    monkeypatch.setattr(listing_page, "stay_on_hold", probe)
    _client(pg_app, admin).post("/bulk_action", data={"action": "status_MEASURED", "selected_order": ids})

    assert len(seen) == 4, seen
    assert {state for _order_id, state in seen} == {"locked"}, seen


def test_blueprint_complete_retry_keeps_other_save(pg_engine, pg_app) -> None:  # noqa: F811
    now = dt.datetime.now(dt.timezone.utc)
    with pg_session(pg_engine) as session:
        admin = _admin(session)
        order_id = _order(session, "RECEIVED", {"workflow": {"stage": "DRAWING"}}).id
        ticket = UploadTicket(
            order_id=order_id, category="blueprint", object_key=OBJECT_KEY, filename="시험도면.png",
            file_type="image", file_size=10, state="COMPLETED", issued_by=admin.id,
            expires_at=now + dt.timedelta(hours=1), completed_at=now,
        )
        session.add(ticket)
        session.add(OrderAttachment(
            order_id=order_id, filename="시험도면.png", file_type="image", category="blueprint",
            file_size=10, storage_key=OBJECT_KEY,
        ))
        session.flush()
        ticket_id = ticket.id
        session.commit()
        session.refresh(admin)
        session.expunge(admin)
    client = _client(pg_app, admin)
    answers: list = []

    def press() -> None:
        answers.append(client.post(
            f"/api/orders/{order_id}/blueprint/complete", json={"ticket_id": ticket_id, "key": OBJECT_KEY},
        ))

    doc = _press_while_someone_saves(pg_engine, order_id, press)
    assert answers[0].status_code == 200, answers[0].get_json()
    assert doc["blueprint"]["current"]["object_key"] == OBJECT_KEY
