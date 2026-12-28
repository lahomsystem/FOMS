"""저장이 끝난 바로 뒤에 다른 일이 끼어들어도 보안 기록이 맞게 남는지 본다."""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import event, text

from db import db_session
from models import Order, SecurityLog, User
from tests.support.client_helpers import client_logged_in
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import Estimate, EstimateOrderMatch

ORDER = 9101
BODY = {"finalPrice": 1000, "estimates": [{"제품": "장롱", "price": 1000}]}


@pytest.fixture()
def client(app, wd, modes) -> Any:
    modes.update(estimate="all", estimate_catalog="all")
    for model in (EstimateOrderMatch, Estimate):
        wd_calculator_session.query(model).delete()
    wd_calculator_session.add(Estimate(id=1, customer_name="김철수", estimate_data=BODY))
    wd_calculator_session.commit()
    db_session.query(Order).filter(Order.id == ORDER).delete()
    db_session.query(SecurityLog).delete()
    user = User(username="estimate-records", password="x", role="ADMIN", name="관리자")
    db_session.add_all([user, Order(id=ORDER, customer_name="홍길동", received_date="2030-01-01", phone="02-0", address="-", product="장롱",
                                    status="MEASURE", is_erp_order=True, structured_data={})])
    db_session.commit()
    return client_logged_in(app, user)


@pytest.fixture()
def after_saving() -> Iterator[list]:
    """견적 DB 저장이 끝난 바로 뒤에 할 일. 한 번씩만 한다."""
    jobs: list = []

    def run(_session: Any) -> None:
        while jobs:
            jobs.pop()()

    event.listen(wd_calculator_session, "after_commit", run)
    yield jobs
    event.remove(wd_calculator_session, "after_commit", run)


def _records(action: str) -> list[str]:
    db_session.expire_all()
    return [row.message for row in db_session.query(SecurityLog).filter(SecurityLog.action == action)]


def test_the_record_has_the_name_i_sent(client, after_saving) -> None:
    """내가 저장한 바로 뒤에 다른 사람이 같은 견적의 이름을 바꿔도 내 기록에는 내가 보낸 이름이 남는다."""
    engine = wd_calculator_session.get_bind()

    def someone_else() -> None:
        with engine.begin() as connection:
            connection.execute(text("UPDATE estimates SET customer_name = '이영희' WHERE id = 1"))

    after_saving.append(someone_else)
    answer = client.post("/api/wdcalculator/save-estimate", json={"estimate_id": 1, "customer_name": "홍길동", "estimate_data": BODY})
    assert answer.get_json()["success"] is True
    wd_calculator_session.expire_all()
    assert wd_calculator_session.get(Estimate, 1).customer_name == "이영희"
    [record] = _records("ESTIMATE_SAVED")
    assert "홍길동" in record and "이영희" not in record


def test_a_link_is_recorded_even_when_nothing_can_be_read_afterwards(client, after_saving) -> None:
    """견적을 이은 바로 뒤에 견적 DB 가 끊겨도, 이은 일이 기록에 남고 이었다고 답한다."""
    engine = wd_calculator_session.get_bind()

    def cut(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        if statement.lstrip().upper().startswith("SELECT") and "estimate_order_match" in statement:
            raise RuntimeError("견적 DB 가 끊겼다")

    after_saving.append(lambda: event.listen(engine, "before_cursor_execute", cut))
    try:
        answer = client.post("/api/wdcalculator/match-order", json={"estimate_id": 1, "order_id": ORDER})
    finally:
        if event.contains(engine, "before_cursor_execute", cut):
            event.remove(engine, "before_cursor_execute", cut)
    assert answer.get_json()["success"] is True
    [link] = wd_calculator_session.query(EstimateOrderMatch).all()
    assert (link.id, link.order_id) == (answer.get_json()["match_id"], ORDER)
    assert len(_records("ESTIMATE_ORDER_MATCHED")) == 1
