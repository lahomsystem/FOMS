"""PostgreSQL 두 연결 — 주문 문서를 고치는 일곱 가지 일은 누가 그 주문을 저장하는 중이면 기다렸다가 그 위에 적는다.

기다리지 않으면 먼저 읽어 둔 옛 문서를 통째로 다시 써서, 그사이 다른 사람이 적은 예약금이 옛 값으로 돌아간다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash

from foms.services import kakao_alimtalk
from models import Order, OrderEvent, User
from tests.postgres._helpers import add_estimate_match, create_wd_tables, pg_session
from tests.support.pg_row_lock_race import final_state, hold_and_write, pg_app  # noqa: F401
from wdcalculator_db import wd_calculator_engine, wd_calculator_session
from wdcalculator_models import Estimate


class Seed(NamedTuple):
    """시험할 주문과 그 주문에 이은 견적, 도면 담당을 바꾼 기록. ``before`` 는 바꾸기 전의 담당이다."""

    order: int
    estimate: int
    event: int
    before: int
    login: dict[str, Any]


class Writing(NamedTuple):
    """주문 문서를 고치는 일 하나. 누르는 방법과, 고친 것이 문서에 남았는지 보는 방법."""

    press: Callable[[Any, Seed], Any]
    is_written: Callable[[dict[str, Any], Seed], bool]


WRITINGS = {
    "현금영수증 발행": Writing(
        lambda client, at: client.post(f"/api/orders/{at.order}/cash-receipt/issue", json={"note": "지류 발행"}),
        lambda sd, at: sd["settlement"]["cash_receipt"]["issued"] is True,
    ),
    "변경 되돌리기": Writing(
        lambda client, at: client.post(
            f"/api/orders/{at.order}/change-events/{at.event}/compensate", json={"reason": "잘못 지정했다"}),
        lambda sd, at: sd["assignments"]["drawing_assignee_user_ids"] == [at.before],
    ),
    "알림톡 도착 확인": Writing(
        lambda client, at: client.post(f"/api/kakao/alimtalk/confirm-channel/{at.order}"),
        lambda sd, at: sd["alimtalk_measurement"]["channel"] == "SMS",
    ),
    "견적 연결 끊기": Writing(
        lambda client, at: client.post(
            "/api/wdcalculator/unmatch-order", json={"estimate_id": at.estimate, "order_id": at.order}),
        lambda sd, at: "wdc_estimate_id" not in sd["meta"],
    ),
    "할 일 만들기": Writing(
        lambda client, at: client.post(f"/api/orders/{at.order}/quest", json={"stage": "CONFIRM"}),
        lambda sd, at: len(sd["quests"]) == 2,
    ),
    "할 일 상태 바꾸기": Writing(
        lambda client, at: client.put(f"/api/orders/{at.order}/quest/status", json={"status": "IN_PROGRESS"}),
        lambda sd, at: sd["quests"][0]["status"] == "IN_PROGRESS",
    ),
    "옛 주문 수정 화면": Writing(
        lambda client, at: client.post(
            f"/edit/{at.order}", data={"measurement_date": "2026-12-31"},
            headers={"X-Requested-With": "XMLHttpRequest"}),
        lambda sd, at: sd["schedule"]["measurement"]["date"] == "2026-12-31",
    ),
}


@pytest.fixture
def bound_app(pg_engine, pg_app, monkeypatch) -> Iterator[Any]:  # noqa: F811
    """견적 DB 와 알림톡 세션도 시험 DB 에 묶은 앱. 솔라피에는 묻지 않고 '문자로 나갔다'고 답한다."""
    create_wd_tables(pg_engine)
    wd_calculator_session.remove()
    wd_calculator_session.configure(bind=pg_engine)
    for name in ("SOLAPI_API_KEY", "SOLAPI_API_SECRET"):
        monkeypatch.setenv(name, "시험")
    monkeypatch.setenv("SOLAPI_SENDER_PHONE", "0212345678")
    monkeypatch.setattr(kakao_alimtalk, "_session_factory", sessionmaker(bind=pg_engine))
    monkeypatch.setattr(kakao_alimtalk, "_solapi_lookup_channel", lambda _message_id: "SMS")
    try:
        yield pg_app
    finally:
        wd_calculator_session.remove()
        wd_calculator_session.configure(bind=wd_calculator_engine)


def _document(assignee: int, estimate: int) -> dict[str, Any]:
    return {
        "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}},
        "site": {"address_full": "서울", "address_main": "서울", "address_detail": ""},
        "workflow": {"stage": "MEASURE"},
        "schedule": {"measurement": {"date": "", "time": ""}, "construction": {"date": ""}},
        "items": [{"product_name": "붙박이장", "price": 1200000}],
        "payment": {"deposit": 100000},
        "assignments": {"drawing_assignee_user_ids": [assignee]},
        "quests": [{"stage": "MEASURE", "title": "실측", "status": "OPEN"}],
        "meta": {"wdc_estimate_id": estimate},
        "alimtalk_measurement": {"sent_at": "2026-12-01T00:00:00", "message_id": "MSG-1", "error": None},
    }


def _seed(pg_engine: Any) -> Seed:
    s = pg_session(pg_engine)
    try:
        admin, before, after = (
            User(username=f"{role}_{time.time_ns()}", password=generate_password_hash("pw"), role="ADMIN",
                 team="CS", name=name, is_active=True)
            for role, name in (("admin", "관리자"), ("before", "김철수"), ("after", "이영희"))
        )
        estimate = Estimate(customer_name="홍길동", estimate_data={})
        s.add_all([admin, before, after, estimate])
        s.flush()
        order = Order(
            received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000", address="서울",
            product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data=_document(after.id, estimate.id),
        )
        s.add(order)
        s.flush()
        event = OrderEvent(
            order_id=order.id, event_type="DRAWING_ASSIGNEE_SET", created_by_user_id=admin.id,
            payload={"before": before.name, "after": after.name, "before_ids": [before.id], "after_ids": [after.id]},
        )
        s.add(event)
        add_estimate_match(s, estimate.id, order.id)
        s.commit()
        return Seed(order.id, estimate.id, event.id, before.id,
                    {"user_id": admin.id, "username": admin.username, "role": admin.role})
    finally:
        s.close()


def press_while_someone_saves(pg_engine: Any, app: Any, name: str) -> None:
    """다른 사람이 예약금을 저장하는 중에 ``name`` 을 누르고, 두 사람이 적은 것이 모두 남았는지 본다."""
    writing, seed = WRITINGS[name], _seed(pg_engine)
    out: dict[str, Any] = {}
    holding = threading.Event()

    def press() -> None:
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(seed.login)
        answer = writing.press(client, seed)
        out["status"], out["text"] = answer.status_code, answer.get_data(as_text=True)[:300]

    def someone_saves(sd: dict[str, Any]) -> None:
        sd["payment"]["deposit"] = 300000

    saving = threading.Thread(target=hold_and_write, args=(pg_engine, seed.order, someone_saves, holding, None, out))
    saving.start()
    assert holding.wait(5.0)
    pressing = threading.Thread(target=press)
    pressing.start()
    pressing.join(20.0)
    saving.join(20.0)

    assert out.get("status") == 200, out
    assert out["blocked"], "저장 중인 주문을 기다리지 않았다"
    document = final_state(pg_engine, seed.order)[0]
    assert writing.is_written(document, seed), "누른 일이 적히지 않았다"
    assert document["payment"]["deposit"] == 300000, "방금 저장한 예약금이 옛 값으로 돌아갔다"


@pytest.mark.parametrize("name", WRITINGS)
def test_writing_keeps_what_another_person_is_saving(pg_engine, bound_app, name) -> None:
    press_while_someone_saves(pg_engine, bound_app, name)
