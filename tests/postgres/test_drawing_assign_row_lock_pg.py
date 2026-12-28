"""도면 담당 지정은 저장하는 중인 전달 · 고객컨펌을 기다렸다가, 그 뒤의 문서에 담당을 적는다.

예전에는 잠그지 않고 읽은 문서에 담당을 적어 통째로 되썼다. 그 사이 저장된 전달 기록과 새 도면, 고객컨펌이
옛 문서로 덮여 사라졌다. 여기서는 연결 하나가 주문을 잠그고 도면 일을 적은 채 기다리는 동안 담당 지정 주소를
다른 스레드에서 부른다.

``plain`` 은 대조다. 담당 지정만 잠그지 않고 읽게 하면 같은 장면에서 먼저 적은 것이 사라져야 한다.
"""
from __future__ import annotations

import copy
import threading
import time

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Query
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from models import Order, User
from tests.postgres._helpers import pg_session, time_suffix
from tests.support.pg_row_lock_race import final_state, pg_app  # noqa: F401

ASKER = "담당 지정"
OLD_FILES = [{"key": "orders/0/drawing_wizard/exports/v1.png", "filename": "v1.png"}]
NEW_FILES = [{"key": "orders/0/drawing_wizard/exports/v2.png", "filename": "v2.png"}]
# pg_stat_activity 는 거래 안에서 처음 읽은 목록을 끝까지 그대로 주어 뒤에 온 연결이 안 보인다. pg_locks 는 늘 지금 것이다.
SOMEONE_WAITS = text("SELECT count(*) FROM pg_locks WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid))")


def _hold_and_write(pg_engine, order_id, write, started, has_read, out) -> None:
    """주문을 잠그고 도면 일을 적은 채, 담당 지정이 읽거나(대조) 이 잠금에 막힐 때까지 기다렸다가 저장한다."""
    with pg_session(pg_engine) as db:
        order = db.query(Order).filter(Order.id == order_id).with_for_update().one()
        doc = copy.deepcopy(order.structured_data)
        write(doc)
        order.structured_data = doc
        flag_modified(order, "structured_data")
        db.flush()
        started.set()
        if has_read is not None:
            assert has_read.wait(10.0), "담당 지정이 읽지 않았다"
        else:
            until = time.monotonic() + 10.0
            while not (blocked := bool(db.execute(SOMEONE_WAITS).scalar())) and time.monotonic() < until:
                time.sleep(0.02)
            out["blocked"] = blocked
        db.commit()


def _send(doc: dict) -> None:
    """도면 전달이 문서에 적는 것."""
    doc["drawing_status"] = "TRANSFERRED"
    doc["drawing_current_files"] = NEW_FILES
    doc["drawing_transfer_history"].append({"action": "TRANSFER", "transferred_at": "2026-09-29 09:00:00", "files": NEW_FILES})


def _confirm(doc: dict) -> None:
    """고객컨펌 확정이 문서에 적는 것."""
    doc["drawing_status"] = "CONFIRMED"
    doc["drawing_transfer_history"].append({"action": "CONFIRM_RECEIPT", "at": "2026-09-29 09:00:00"})


def _user(name: str, tag: str) -> User:
    return User(username=f"as_{tag}", password=generate_password_hash("pw"), role="STAFF", team="DRAWING", name=name, is_active=True)


def _order() -> Order:
    return Order(
        received_date="2026-09-29", customer_name="홍길동", phone="010-0000-0000", address="서울", product="붙박이장",
        status="DRAWING", erp_stage_code="DRAWING", is_erp_order=True, manager_name="영업",
        structured_data={
            "parties": {"customer": {"name": "홍길동"}, "manager": {"name": "영업"}}, "workflow": {"stage": "DRAWING"},
            "drawing_status": "RETURNED", "drawing_current_files": OLD_FILES, "drawing_transfer_history": [], "assignments": {},
        })


@pytest.fixture
def seeded(pg_engine):
    """담당을 지정하는 사람, 담당이 될 사람의 번호, 주문 둘의 번호."""
    with pg_session(pg_engine) as db:
        tag = time_suffix()
        asker, picked, orders = _user("김철수", f"{tag}a"), _user("이영희", f"{tag}b"), [_order(), _order()]
        db.add_all([asker, picked, *orders])
        db.commit()
        return {"user_id": asker.id, "username": asker.username, "role": asker.role}, picked.id, [order.id for order in orders]


@pytest.fixture
def no_lock(monkeypatch):
    """담당 지정만 잠그지 않고 읽게 하는 함수. 부르면 주문을 읽은 순간 켜지는 신호를 준다."""
    has_read = threading.Event()
    was = Query.with_for_update

    def is_asker() -> bool:
        return threading.current_thread().name == ASKER

    def loaded(_order: Order, _context: object) -> None:
        if is_asker():
            has_read.set()

    def start() -> threading.Event:
        monkeypatch.setattr(Query, "with_for_update", lambda query, *given, **named: query if is_asker() else was(query, *given, **named))
        event.listen(Order, "load", loaded)
        return has_read

    yield start
    if event.contains(Order, "load", loaded):
        event.remove(Order, "load", loaded)


def _race(pg_engine, app, order_id, write, signed, ask, has_read=None) -> dict:
    """``write`` 를 적은 연결이 주문을 쥔 동안 ``ask`` 를 부르고, 답과 기다렸는지를 준다."""
    started, out = threading.Event(), {}
    url, body = ask

    def call() -> None:
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(signed)
        answer = client.post(url, json=body)
        out["status"], out["json"] = answer.status_code, answer.get_json()

    holder = threading.Thread(target=_hold_and_write, args=(pg_engine, order_id, write, started, has_read, out))
    asker = threading.Thread(target=call, name=ASKER)
    holder.start()
    assert started.wait(5.0), "먼저 적는 쪽이 주문을 잠그지 못했다"
    asker.start()
    asker.join(15.0)
    holder.join(15.0)
    assert out.get("status") == 200, out
    return out


def _ask(kind: str, order_id: int, other_id: int, picked: int) -> tuple[str, dict]:
    if kind == "one":
        return f"/api/orders/{order_id}/assign-draftsman", {"user_ids": [picked]}
    return "/api/orders/batch-assign-draftsman", {"order_ids": [other_id, order_id], "user_ids": [picked]}


@pytest.mark.parametrize("write", [_send, _confirm], ids=["send", "confirm"])
@pytest.mark.parametrize("kind", ["one", "many"])
@pytest.mark.parametrize("mode", ["lock", "plain"])
def test_assigning_keeps_what_was_saved_meanwhile(pg_engine, pg_app, seeded, no_lock, mode, kind, write):  # noqa: F811
    signed, picked, (other_id, order_id) = seeded
    has_read = no_lock() if mode == "plain" else None
    out = _race(pg_engine, pg_app, order_id, write, signed, _ask(kind, order_id, other_id, picked), has_read)
    doc, _version = final_state(pg_engine, order_id)
    assert doc["assignments"]["drawing_assignee_user_ids"] == [picked]
    wanted: dict = {"drawing_status": "RETURNED", "drawing_current_files": OLD_FILES, "drawing_transfer_history": []}
    if mode == "plain":
        assert {name: doc[name] for name in wanted} == wanted, "대조가 듣지 않는다. 먼저 적은 것이 남아 있다"
        return
    write(wanted)
    assert out["blocked"], "담당 지정이 기다리지 않았다"
    assert {name: doc[name] for name in wanted} == wanted
    if kind == "many":
        assert final_state(pg_engine, other_id)[0]["assignments"]["drawing_assignee_user_ids"] == [picked]
