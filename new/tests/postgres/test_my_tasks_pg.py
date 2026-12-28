"""영업 '내 할 일'의 조회가 PostgreSQL 에서도 SQLite 와 같은 답을 주는지.

PostgreSQL 에 주문을 넣고, 같은 줄을 그대로 SQLite 에 옮겨 양쪽에서 같은 것을 묻는다.
이름 · 전화 · 주소는 모두 지어낸 것이다. ``FOMS_TEST_DATABASE_URL`` 이 없으면 conftest 가 건너뛴다.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from db import Base, db_session
from foms.areas.my_tasks.queries.documents import RowWords, row_words
from foms.areas.my_tasks.queries.mine import MineOrder, my_orders
from foms.areas.my_tasks.service.board import my_tasks
from foms.services.orders.sales_delivery_link import write_link
from models import Order, OrderAssignment, OrderEvent, OrderScheduleDate, OrderShareToken, User
from tests.support.my_tasks_orders import (
    NOW,
    arrived,
    as_round,
    make_seller,
    opened_as,
    put_link,
    put_order,
    put_send,
    recent,
)
from tests.support.pg_app_fixture import pg_app  # noqa: F401

#: SQLite 로 옮기는 표. 주문 목록을 만들 때 읽는 것은 모두 여기에 있다.
_TABLES = tuple(
    model.__table__
    for model in (User, Order, OrderAssignment, OrderScheduleDate, OrderEvent, OrderShareToken)
)
_AS = {"status": "AS_RECEIVED"}


@pytest.fixture
def tag(pg_app) -> str:  # noqa: F811
    """시험마다 다른 꼬리표. PostgreSQL 자료는 이 파일이 끝날 때까지 남는다."""
    return uuid.uuid4().hex[:8]


@pytest.fixture
def seller(tag: str) -> User:
    return make_seller(f"seller{tag}", f"시험영업{tag}")


def _other(tag: str) -> User:
    return make_seller(f"other{tag}", f"기준영업{tag}")


@contextmanager
def _sqlite_copy(pg_engine: Engine) -> Iterator[None]:
    """PostgreSQL 의 줄을 그대로 옮긴 SQLite 에 전역 세션을 잠깐 묶는다.

    조회 조건을 만드는 코드가 전역 세션을 보고 데이터베이스 종류를 가리므로 세션을 통째로 바꾼다.
    """
    copy = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=copy)
    with pg_engine.connect() as source, copy.begin() as target:
        for table in _TABLES:
            rows = [dict(row) for row in source.execute(select(table)).mappings()]
            if rows:
                target.execute(table.insert(), rows)
    db_session.remove()
    db_session.configure(bind=copy)
    try:
        yield
    finally:
        db_session.remove()
        db_session.configure(bind=pg_engine)
        copy.dispose()


def _on_both(pg_engine: Engine, ask: Any) -> tuple[Any, Any]:
    """`ask()` 를 PostgreSQL 과 SQLite 에서 한 번씩 부른 답."""
    db_session.expire_all()
    assert db_session.get_bind().dialect.name == "postgresql"
    on_pg = ask()
    with _sqlite_copy(pg_engine):
        assert db_session.get_bind().dialect.name == "sqlite"
        on_sqlite = ask()
    return on_pg, on_sqlite


def _overwrite(number: int, **values: Any) -> None:
    """저장 코드를 거치지 않고 줄의 값을 바꾼다.

    저장할 때는 문서를 보고 표의 칸을 다시 적고, 옛 주문에 남은 어긋난 꼴은 저장 코드를 지나지 못한다.
    """
    db_session.query(Order).filter(Order.id == number).update(values)
    db_session.commit()


def _spoil(number: int, columns: dict[str, Any] | None = None, **sections: Any) -> None:
    """넣어 둔 주문의 문서 칸과 표의 칸을 그대로 바꿔 적는다."""
    doc = {**db_session.get(Order, number).structured_data, **sections}
    _overwrite(number, structured_data=doc, **(columns or {}))


def _mine(user_id: int) -> list[MineOrder]:
    return my_orders(db_session, db_session.get(User, user_id))


def _parties(manager: dict[str, Any]) -> dict[str, Any]:
    return {"customer": {"name": "가상손님", "phone": "010-0000-0000"}, "manager": manager}


# ── 내 주문 ──────────────────────────────────────────────────────────────


def test_담당이_적힌_자리마다_내_주문을_SQLite_와_똑같이_찾는다(pg_engine, seller, tag):
    me, my_id, somebody = seller.name, seller.id, f"다른영업{tag}"
    nobody = {"parties": _parties({"name": somebody})}

    def put(manager_column: str, **doc: Any) -> int:
        number = put_order(None, "DRAWING", **{**nobody, **doc})
        _overwrite(number, manager_name=manager_column)
        return number

    def assigned(source: str) -> int:
        number = put(somebody)
        db_session.add(OrderAssignment(
            order_id=number, user_id=my_id, domain="SALES", source=source, active=True, assigned_by_user_id=my_id,
        ))
        db_session.commit()
        return number

    mine = [
        put(me),
        put(somebody, parties=_parties({"name": me})),
        put(somebody, parties=_parties({"name": somebody, "names": [somebody, me]})),
        put(somebody, workflow={"stage": "DRAWING", "current_quest": {"owner_person": me}}),
        put(somebody, assignments={"sales_assignee_user_ids": [my_id]}),
        put(somebody, assignments={"sales_assignee_user_ids": [9999999, my_id, 8888888]}),
        assigned("TEAM_REPLACE"),
    ]
    assigned("INITIAL_OWNER")
    put(somebody)
    put(f"{me}님")
    put(somebody, parties=_parties({"name": f"{me}님"}))
    put(somebody, assignments={"sales_assignee_user_ids": [int(f"{my_id}1"), int(f"1{my_id}")]})

    on_pg, on_sqlite = _on_both(pg_engine, lambda: _mine(my_id))

    assert [one.id for one in on_pg] == mine
    assert on_pg == on_sqlite


def test_묶음을_가르는_칸이_SQLite_와_같다(pg_engine, seller):
    drawn = put_order(seller, "DRAWING", **arrived("2026-12-21T10:00"))
    old_only = put_order(seller, "CONFIRM", drawing={"status": "TRANSFERRED"})
    as_open = put_order(
        seller, "CS", columns=_AS, **opened_as(as_round("TRANSFERRED", ("TRANSFER", "2026-12-23T10:00", ""))),
    )
    built = put_order(seller, "CONSTRUCTION", built="2027-01-20", **arrived("2026-11-01T10:00"))
    unmeasured = put_order(seller, "MEASURE")
    self_done = put_order(seller, "MEASURE", columns={
        "is_self_measurement": True, "measurement_completed": True, "regional_sales_order_upload": True,
        "regional_blueprint_sent": True, "regional_order_upload": True,
    })
    broken = put_order(seller, "DRAWING")
    _spoil(broken, drawing="옛 메모", assignments="옛 메모")

    on_pg, on_sqlite = _on_both(pg_engine, lambda: _mine(seller.id))
    found = {one.id: one for one in on_pg}

    assert list(found) == [drawn, old_only, as_open, built, unmeasured, self_done, broken]
    assert (found[drawn].drawing_status, found[drawn].awaits_confirm) == ("TRANSFERRED", True)
    assert (found[old_only].drawing_status, found[old_only].old_drawing_status) == ("", "TRANSFERRED")
    assert (found[as_open].as_open, found[as_open].as_drawing_status) == (True, "TRANSFERRED")
    assert (found[built].install_line, found[built].as_open) == (True, False)
    assert (found[unmeasured].maybe_unmeasured, found[unmeasured].self_measured) == (True, False)
    assert found[self_done].self_measured is True
    assert (found[broken].drawing_status, found[broken].old_drawing_status) == ("", "")
    assert on_pg == on_sqlite


# ── 줄에 적을 칸 ─────────────────────────────────────────────────────────

_ITEMS = [{"product_name": "붙박이장"}]
_DOCUMENT = RowWords("가상손님", "010-0000-0000", "서울시 가상구 시험로 1", _ITEMS)
_COLUMN_VALUES = {"customer_name": "칸손님", "phone": "010-0000-2222", "address": "서울시 가상구 칸길 3"}
_COLUMN = RowWords("칸손님", "010-0000-2222", "서울시 가상구 칸길 3", _ITEMS)

#: (문서에서 바꿀 칸, 기대하는 값). 표의 옛 칸에는 늘 `_COLUMN_VALUES` 를 적는다.
_WORDS = {
    "문서_값이_옛_칸보다_먼저": ({}, _DOCUMENT),
    "문서에_묶음이_비어_있음": ({"parties": {}, "site": {}}, _COLUMN),
    "문서의_글이_빈_글": (
        {"parties": {"customer": {"name": "", "phone": ""}}, "site": {"address_full": "", "address_main": ""}},
        _COLUMN,
    ),
    "문서의_값이_null": (
        {"parties": {"customer": {"name": None, "phone": None}}, "site": {"address_full": None}},
        _COLUMN,
    ),
    "큰_주소만_있음": (
        {"site": {"address_main": "서울시 가상구 큰길 4"}},
        _DOCUMENT._replace(address="서울시 가상구 큰길 4"),
    ),
    "묶음_자리에_글이_있음": ({"parties": "옛 메모", "site": "옛 메모"}, _COLUMN),
    "손님_자리에_글이_있음": (
        {"parties": {"customer": "옛 메모"}, "site": ["옛 메모"]},
        _COLUMN,
    ),
    "품목이_null": ({"items": None}, _DOCUMENT._replace(items=None)),
    "품목이_빈_목록": ({"items": []}, _DOCUMENT._replace(items=[])),
    "품목이_글": ({"items": "붙박이장 한 조"}, _DOCUMENT._replace(items="붙박이장 한 조")),
    "이름과_전화가_숫자": (
        {"parties": {"customer": {"name": 101, "phone": 1000000000}}},
        _DOCUMENT._replace(name="101", phone="1000000000"),
    ),
}


@pytest.mark.parametrize("doc, expected", list(_WORDS.values()), ids=list(_WORDS))
def test_줄에_적을_칸이_SQLite_와_같다(pg_engine, seller, doc, expected):
    number = put_order(seller, "DRAWING")
    _spoil(number, _COLUMN_VALUES, **doc)

    on_pg, on_sqlite = _on_both(pg_engine, lambda: row_words(db_session, [number]))

    assert on_pg == {number: expected}
    assert on_sqlite == on_pg


# ── 목록 전체 ────────────────────────────────────────────────────────────


def _as_with_drawing(seller: User) -> int:
    doc = opened_as(as_round("TRANSFERRED", ("TRANSFER", "2026-12-23T10:00", "")))
    doc["shipment"] = {"as_content": "문짝 수정"}
    doc["schedule"] = {"as_visit": {"date": "2026-12-30"}}
    return put_order(seller, "CS", columns=_AS, **doc)


def _as_delivered_by_sales(seller: User, ref: int) -> int:
    doc = opened_as(content="손잡이 전달")
    doc["shipment"] = {"as_content": "손잡이 전달", "sales_delivery": True}
    write_link(
        doc, ref_order_id=ref, ref_date="2026-12-29", ref_manager="기준영업",
        actor_user_id=seller.id, actor_name=seller.name,
    )
    return put_order(seller, "CS", columns=_AS, **doc)


def test_목록_전체가_SQLite_와_같다(pg_engine, seller, tag):
    ref = put_order(_other(tag), "MEASURE", measured="2026-12-28")
    with_drawing = _as_with_drawing(seller)
    delivered = _as_delivered_by_sales(seller, ref)
    drawn = put_order(
        seller, "DRAWING", built="2026-12-28", totals={"balance": "480000"}, **arrived("2026-12-21T10:00"),
    )
    put_send(drawn, "2026-12-22T11:00", by=seller)
    put_link(drawn, "2026-12-22T11:00", by=seller, views=2, viewed="2026-12-23T09:00")
    drawing = put_order(seller, "DRAWING")
    unmeasured = put_order(seller, "MEASURE")
    later = put_order(seller, "CONSTRUCTION", built="2027-01-20")
    not_built = put_order(seller, "CONSTRUCTION", built="2026-12-22", totals={"balance_amount": 640_000})
    owes = put_order(
        seller, "COMPLETED", built="2026-12-19", stage_at=recent(), totals={"balance_amount": 350_000},
    )
    seller_id = seller.id

    on_pg, on_sqlite = _on_both(
        pg_engine, lambda: my_tasks(db_session, db_session.get(User, seller_id), NOW)
    )

    numbers = {
        key: {row["id"] for row in on_pg[key]}
        for key in (
            "as_drawings", "confirms", "payments", "waiting", "builds", "unbuilt", "overdue", "unpaid_after", "schedule",
            "unplanned",
        )
    }
    assert numbers["as_drawings"] == {with_drawing}
    assert numbers["confirms"] == {drawn}
    assert numbers["payments"] == {drawn}
    assert drawing in numbers["waiting"]
    assert numbers["overdue"] == {not_built}
    assert numbers["unpaid_after"] == {owes}
    assert numbers["unbuilt"] == {drawing, unmeasured}
    assert numbers["builds"] == {drawn, later}
    assert {with_drawing, delivered} <= numbers["schedule"]
    assert ref not in set().union(*numbers.values())
    assert any(row["id"] == delivered and row["date"] == "2026-12-28" for row in on_pg["schedule"])
    assert on_pg == on_sqlite
