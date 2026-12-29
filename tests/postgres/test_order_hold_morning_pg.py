"""보류 확인 알림이 PostgreSQL 에서 WORKER 둘이 함께 돌아도 한 번만 가는지. SQLite 는 주문 잠금을 흉내 내지 못한다.

``FOMS_TEST_DATABASE_URL`` 이 없으면 conftest 가 건너뛴다. 이름은 모두 지어낸 것이다.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from foms.areas.my_tasks.queries.holds import orders_to_check
from foms.core.clock import get_today_kst, now_kst
from foms.services.order_hold.morning import remind_holds_to_check
from models import Notification, Order, OrderEvent, User

pytestmark = pytest.mark.usefixtures("_on")


@pytest.fixture
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")


@pytest.fixture
def sessions(pg_engine: Any) -> Any:
    opened: list[Session] = []

    def open_one() -> Session:
        opened.append(sessionmaker(bind=pg_engine)())
        return opened[-1]

    yield open_one
    for session in opened:
        session.close()


def _held(session: Session) -> int:
    """오늘 다시 확인할 보류 주문 하나와 도면팀 한 사람."""
    today, tag = get_today_kst().isoformat(), uuid.uuid4().hex[:8]
    hold = {"active": True, "reason": "까닭", "stage": "DRAWING", "check_date": today,
            "owner": {"kind": "team", "id": "DRAWING", "name": "도면팀"}}
    session.add(User(username=f"draw{tag}", password="x", role="STAFF", team="DRAWING", name="가짜도면", is_active=True))
    order = Order(received_date=today, customer_name="홍길동", phone="010-0000-0000", address="서울", product="붙박이장",
                  status="ON_HOLD", erp_stage_code="DRAWING", is_erp_order=True,
                  structured_data={"parties": {"customer": {"name": "홍길동"}}, "workflow": {"stage": "DRAWING", "hold": hold}})
    session.add(order)
    session.flush()
    session.add(OrderEvent(order_id=order.id, event_type="ORDER_HELD", payload={}))
    session.commit()
    return order.id


def _at_ten() -> Any:
    return now_kst().replace(hour=10, minute=0)


def test_two_workers_tell_once(sessions: Any) -> None:
    first, second = sessions(), sessions()
    number = _held(first)
    assert remind_holds_to_check(first, now=_at_ten())["reminded"] == 1
    # 첫 일꾼이 아직 저장하지 않았다. 둘째는 기다리지 않고 넘어간다.
    assert remind_holds_to_check(second, now=_at_ten())["reminded"] == 0
    second.rollback()
    first.commit()
    assert remind_holds_to_check(second, now=_at_ten())["checked"] == 0
    assert second.query(Notification).filter_by(order_id=number).count() == 1


def test_undone_reminder_goes_next_time(sessions: Any) -> None:
    first, second = sessions(), sessions()
    _held(first)
    assert remind_holds_to_check(first, now=_at_ten())["reminded"] == 1
    first.rollback()
    assert remind_holds_to_check(second, now=_at_ten())["reminded"] == 1
    second.commit()


def test_my_tasks_reads_the_same_orders(sessions: Any) -> None:
    session = sessions()
    number = _held(session)
    assert number in [order.id for order in orders_to_check(session, get_today_kst().isoformat())]
    assert number not in [order.id for order in orders_to_check(session, "2020-01-01")]
