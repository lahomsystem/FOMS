"""PostgreSQL 두 연결 — 시공시간 두 칸을 맞추는 일이, 그사이 다른 사람이 저장한 예약금을 되돌리지 않는다.

시공시간이 한쪽 칸에만 있는 오래된 주문은 비고나 좌표만 고쳐도 문서가 함께 적힌다. 읽은 지 오래된 문서를
그대로 적으면 그사이 저장된 것이 옛 값으로 돌아간다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import copy
import json
import threading
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

from models import Order
from tests.postgres._helpers import pg_session, wait_until_someone_waits

DEPOSIT_SAVED = text("UPDATE orders SET structured_data = jsonb_set(structured_data, '{payments,deposit}', '300000')"
                     " WHERE id = :id")
ONE_SIDED = [
    pytest.param({"schedule": {"construction": {"date": "2027-02-10", "time": "10:00"}}}, id="주문 칸만 있음"),
    pytest.param({"shipment": {"construction_time": "10:00"}}, id="출고 칸만 있음"),
]


def _old_order(pg_engine, times: dict[str, Any]) -> int:
    """시공시간이 한쪽에만 있는 오래된 주문. 맞추는 일이 생기기 전에 저장된 모양이라 SQL 로 바로 적는다."""
    session = pg_session(pg_engine)
    try:
        order = Order(received_date="2026-10-01", customer_name="홍길동", phone="010-0000-0000", address="서울 강남구 1",
                      product="붙박이장", status="RECEIVED", is_erp_order=True,
                      structured_data={"payments": {"deposit": 100000}})
        session.add(order)
        session.commit()
        order_id = int(order.id)
        document = {**copy.deepcopy(times), "payments": {"deposit": 100000}}
        session.execute(text("UPDATE orders SET structured_data = CAST(:doc AS jsonb) WHERE id = :id"),
                        {"doc": json.dumps(document), "id": order_id})
        session.commit()
        return order_id
    finally:
        session.close()


def _someone_saves_a_deposit(pg_engine, order_id: int) -> None:
    with pg_engine.begin() as conn:
        conn.execute(DEPOSIT_SAVED, {"id": order_id})


def _document(pg_engine, order_id: int) -> dict[str, Any]:
    with pg_engine.connect() as conn:
        return conn.execute(text("SELECT structured_data FROM orders WHERE id = :id"), {"id": order_id}).scalar_one()


def _both_times(document: dict[str, Any]) -> list[str]:
    return [document["schedule"]["construction"]["time"], document["shipment"]["construction_time"]]


@pytest.mark.parametrize("times", ONE_SIDED)
def test_a_save_that_leaves_the_document_alone_keeps_the_new_deposit(pg_engine, times):
    order_id = _old_order(pg_engine, times)
    session = pg_session(pg_engine)
    try:
        order = session.get(Order, order_id)
        assert order.structured_data["payments"]["deposit"] == 100000
        _someone_saves_a_deposit(pg_engine, order_id)
        order.notes = "엘리베이터 없음"
        session.commit()
    finally:
        session.close()

    document = _document(pg_engine, order_id)
    assert document["payments"]["deposit"] == 300000
    assert _both_times(document) == ["10:00", "10:00"]


@pytest.mark.parametrize("times", ONE_SIDED)
def test_a_save_waits_for_a_deposit_that_is_being_saved(pg_engine, times):
    """예약금 저장이 아직 끝나지 않았으면, 기다렸다가 새 예약금이 든 문서에서 시공시간을 맞춘다."""
    order_id = _old_order(pg_engine, times)

    def save_notes() -> None:
        session = pg_session(pg_engine)
        try:
            session.get(Order, order_id).notes = "엘리베이터 없음"
            session.commit()
        finally:
            session.close()

    other = pg_session(pg_engine)
    saving = threading.Thread(target=save_notes)
    try:
        other.execute(DEPOSIT_SAVED, {"id": order_id})
        saving.start()
        assert wait_until_someone_waits(other), "비고 저장이 예약금 저장을 기다리지 않았다"
        other.commit()
    finally:
        other.close()
        saving.join(20)

    document = _document(pg_engine, order_id)
    assert document["payments"]["deposit"] == 300000
    assert _both_times(document) == ["10:00", "10:00"]


@pytest.mark.parametrize("times", ONE_SIDED)
def test_a_save_that_changes_the_document_still_fills_the_other_time(pg_engine, times):
    """문서를 고친 저장은 전과 같다. 고친 것이 남고 빈 칸도 채워진다."""
    order_id = _old_order(pg_engine, times)
    session = pg_session(pg_engine)
    try:
        order = session.get(Order, order_id)
        document = copy.deepcopy(order.structured_data)
        document["payments"]["deposit"] = 200000
        order.structured_data = document
        flag_modified(order, "structured_data")
        session.commit()
    finally:
        session.close()

    document = _document(pg_engine, order_id)
    assert document["payments"]["deposit"] == 200000
    assert _both_times(document) == ["10:00", "10:00"]
