"""쉬려는 날에 잡힌 일정: 새 코드가 옛 코드와 같은 날과 같은 수를 센다."""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.areas.dayoff.service import schedule as new
from foms.services import installer_dayoff_schedule as old
from models import Order, OrderScheduleDate
from tests.areas.dayoff.seeds import ME, OTHER, add_work
from tests.areas.ship_assign.seeds import add_order

DAY = datetime.date


@pytest.fixture()
def work(client) -> None:
    """잡힌 시공과, 세지 말아야 할 지운 주문 · AS · 옛 방식 주문 · 시공이 아닌 날."""
    add_work()
    gone = add_order(days=("2026-12-24",), workers=[ME.name])
    db_session.get(Order, gone).status = "DELETED"
    db_session.commit()
    add_order(days=("2026-12-24",), workers=[ME.name], status="AS_RECEIVED")
    add_order(days=("2026-12-24",), document={"items": []})
    paper = add_order(days=("2026-12-24",), workers=[ME.name])
    db_session.get(Order, paper).is_erp_order = False
    measured = add_order(days=("2026-12-28",), workers=[ME.name])
    db_session.add(OrderScheduleDate(order_id=measured, kind="measurement", date="2026-12-24", source="test"))
    db_session.commit()


@pytest.mark.parametrize("dates", [
    [], [None, ""], ["2026-12-23"], ["2026-12-23", "2026-12-23"], ["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"],
    ["2099-01-01"],
])
def test_날마다_잡힌_수(work, dates) -> None:
    counted = new.worker_day_counts(db_session, dates)
    assert counted == old.worker_day_counts(db_session, dates)
    if dates == ["2026-12-23"]:
        assert counted["2026-12-23"][ME.name] == 2


@pytest.mark.parametrize("name", [ME.name, f" {ME.name}", OTHER.name, "", "가짜없음"])
@pytest.mark.parametrize("start, end", [
    (DAY(2026, 12, 1), DAY(2026, 12, 31)), (DAY(2026, 12, 23), DAY(2026, 12, 23)), (DAY(2026, 12, 24), DAY(2026, 12, 28)),
    (DAY(2026, 12, 31), DAY(2026, 12, 1)),
])
def test_시공이_잡힌_날(work, name, start, end) -> None:
    dates = new.worker_work_dates(db_session, name, start, end)
    assert dates == old.worker_work_dates(db_session, name, start, end)
    if name == ME.name and start.day == 1:
        assert {"2026-12-23", "2026-12-28", "2026-12-29"} <= set(dates)


def test_한_주문이_그날_줄을_여러_개_가져도_한_곳으로_센다(client) -> None:
    order_id = add_order(days=("2026-12-23",), workers=[ME.name])
    db_session.add(OrderScheduleDate(order_id=order_id, kind="construction", date="2026-12-23", source="beta_item", item_index=1))
    db_session.commit()
    counted = new.worker_day_counts(db_session, ["2026-12-23"])
    assert counted == old.worker_day_counts(db_session, ["2026-12-23"]) == {"2026-12-23": {ME.name: 1}}


def test_옛_방식_주문은_시공_날짜_줄이_남아도_세지_않는다(client) -> None:
    paper = add_order(days=("2026-12-23",), workers=[ME.name])
    db_session.get(Order, paper).is_erp_order = False
    db_session.commit()
    db_session.query(OrderScheduleDate).filter_by(order_id=paper).delete()
    db_session.add(OrderScheduleDate(order_id=paper, kind="construction", date="2026-12-23", source="test"))
    db_session.commit()
    counted = new.worker_day_counts(db_session, ["2026-12-23"])
    assert counted == old.worker_day_counts(db_session, ["2026-12-23"]) == {}
