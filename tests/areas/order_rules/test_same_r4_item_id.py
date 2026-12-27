"""일정 줄의 품목 번호(``item_id``) · 품목 자리 · 출처를 옛 코드와 새 코드가 같게 적는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.order_rules.service import date_specs as new_specs
from foms.services import order_date_sync as old_specs
from models import Order, OrderItemIdentity, OrderScheduleDate

ITEMS = [
    {"product_name": "장 0", "measurement_date": "2031-02-01", "construction_date": "2031-03-01"},
    {"product_name": "장 1", "measurement_date": "2031-02-02", "construction_date": "2031-03-02, 2031-03-03"},
    {"product_name": "번호 없는 장", "measurement_date": "2031-02-03", "construction_date": "2031-03-04"},
    {"product_name": "은퇴한 번호만 있는 장", "construction_date": "2031-03-05"},
    {"product_name": "앞과 같은 날", "construction_date": "2031-03-01"},
]


@pytest.fixture()
def order(app: Any) -> Order:
    row = Order(received_date="2030-01-01", customer_name="김철수", phone="010-0000-0000", address="서울", product="장",
                status="MEASURE", is_erp_order=True,
                structured_data={"schedule": {"construction": {"date": "2031-04-01"}}, "items": ITEMS})
    db_session.add(row)
    db_session.commit()
    db_session.query(OrderItemIdentity).filter_by(order_id=row.id).delete()
    for index, key, active in ((0, "a", True), (1, "b", True), (3, "gone", False), (4, "e", True)):
        db_session.add(OrderItemIdentity(id=f"00000000-0000-0000-0000-{key:0>12}", order_id=row.id,
                                         item_index=index, is_active=active))
    db_session.commit()
    return row


def _rows(module: Any, row: Order) -> list[tuple[Any, ...]]:
    """일정 줄을 비우고 한쪽 코드로 새로 만든다. 저장하지 않고 되감는다."""
    with db_session.no_autoflush:
        row.schedule_dates = []
        assert module.sync_order_dates(row, db_session) is True
        made = [(line.kind, line.date, line.source, line.item_index,
                 None if line.item_id is None else str(line.item_id))
                for line in row.schedule_dates if isinstance(line, OrderScheduleDate)]
    db_session.rollback()
    return made


def test_item_rows_carry_the_same_ids(order: Order) -> None:
    old, new = (_rows(module, order) for module in (old_specs, new_specs))
    assert new == old
    by_day = {(kind, day): (source, index, item_id and item_id[-4:].lstrip("0")) for kind, day, source, index, item_id in old}
    assert by_day[("construction", "2031-04-01")] == ("beta_schedule", None, None)
    assert by_day[("construction", "2031-03-01")] == ("beta_item", 0, "a")
    assert by_day[("construction", "2031-03-03")] == ("beta_item", 1, "b")
    assert by_day[("construction", "2031-03-04")] == ("beta_item", 2, None)
    assert by_day[("construction", "2031-03-05")] == ("beta_item", 3, None)
    assert by_day[("measurement", "2031-02-02")] == ("beta_item", 1, "b")
    assert len(old) == len(by_day) == 9
