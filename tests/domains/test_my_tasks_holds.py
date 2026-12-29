"""'내 할 일'의 보류 확인. 이름 · 전화 · 주소는 모두 지어낸 것이다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import event

from db import db_session
from models import OrderEvent, User
from tests.support.my_tasks_orders import board, make_seller, put_order
from tests.support.users import create_user

SALES = {"kind": "team", "id": "SALES", "name": "영업팀"}
TODAY, PAST, LATER = "2026-12-24", "2026-12-21", "2026-12-25"


@pytest.fixture(autouse=True)
def _on(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_MY_TASKS", "1")
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")


@pytest.fixture
def seller(app: Any) -> User:
    return make_seller()


def _held(owner: User, check_date: str, *, by: Any = SALES, stage: str = "MEASURE", columns: Any = None, **hold: Any) -> int:
    """`check_date` 에 다시 확인하기로 한 보류 주문."""
    doc = {"active": True, "reason": "고객 답을 기다림", "stage": stage, "owner": by, "check_date": check_date, **hold}
    number = put_order(owner, stage, built="2027-01-20", workflow={"stage": stage, "hold": doc},
                       columns={"status": "ON_HOLD", **(columns or {})})
    db_session.add(OrderEvent(order_id=number, event_type="ORDER_HELD", payload={}))
    db_session.commit()
    return number


def test_today_and_past_ones_are_listed_and_counted(seller: User) -> None:
    today, past, _ = _held(seller, TODAY), _held(seller, PAST, memo="오후에 전화"), _held(seller, LATER)
    seen = board(seller)
    assert [(row["id"], row["late"]) for row in seen["holds"]] == [(past, True), (today, False)]
    assert (seen["counts"]["todo"], seen["counts"]["late"]) == (2, 1)
    assert seen["holds"][0] == {
        "id": past, "name": "가상손님", "phone": "010-0000-0000", "item": "붙박이장", "reason": "고객 답을 기다림", "only": [],
        "memo": "오후에 전화", "check_date": PAST, "late": True, "due": "2027-01-20", "can": True}


def test_only_what_i_check(seller: User) -> None:
    other = make_seller("other", "다른영업")
    _held(other, TODAY)
    _held(seller, TODAY, by={"kind": "team", "id": "CS", "name": "CS팀"})
    _held(seller, TODAY, by={"kind": "user", "id": other.id, "name": other.name})
    mine = _held(other, TODAY, by={"kind": "user", "id": seller.id, "name": seller.name})
    assert [row["id"] for row in board(seller)["holds"]] == [mine]


def test_hold_without_an_owner_is_the_sellers_only_in_sales_stages(seller: User) -> None:
    mine = _held(seller, TODAY, by=None)
    _held(seller, TODAY, by=None, stage="DRAWING")
    assert [row["id"] for row in board(seller)["holds"]] == [mine]


def test_released_and_finished_orders_are_gone(seller: User) -> None:
    _held(seller, TODAY, active=False)
    _held(seller, TODAY, stage="COMPLETED", columns={"status": "COMPLETED"})
    assert board(seller)["holds"] == []


def test_who_only_looks_cannot_change(app: Any) -> None:
    viewer = create_user("viewer", "보기만", role="VIEWER", team="SALES")
    _held(viewer, TODAY)
    assert [row["can"] for row in board(viewer)["holds"]] == [False]


def test_switched_off_is_as_before_and_reads_nothing_more(seller: User, monkeypatch: pytest.MonkeyPatch) -> None:
    _held(seller, TODAY)
    asked: list[str] = []
    engine = db_session.get_bind()

    def count(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        asked.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        board(seller)
        turned_on = len(asked)
        monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
        asked.clear()
        seen = board(seller)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert (seen["holds"], seen["counts"]["todo"], turned_on - len(asked)) == ([], 0, 1)
