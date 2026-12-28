"""본 흐름이 열린 AS 접수 집의 AS 방문 날 현장 상세(2026-12-21 운영 #2208 배용준).

첫 화면 카드는 그날 일정 줄 종류로 'AS 방문' 카드를 만드는데, 상세는 주문 상태(as_hides_main_flow)만 보고
시공 줄로 만들어 단계가 비고 빈 화면이 떴다 — 'AS 도면' 단추를 눌러도 빈 화면.
상세도 그날 일정 줄 종류로 정한다. 대조군: 같은 집의 시공일 상세는 시공 줄 그대로. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.support.construction_home_paths import day_row_kinds
from models import Order, OrderScheduleDate
from tests.domains.test_construction_wish_day_1217 import _d, _plain_order


@pytest.fixture()
def db(app):
    yield db_session


def _as_open_flow_order() -> Order:
    oid = _plain_order("가짜AS집", day=_d(1), stage="PRODUCTION")
    order = db_session.get(Order, oid)
    order.status = "AS_RECEIVED"  # AS 접수 · 본 흐름(생산)은 열린 채
    db_session.add(OrderScheduleDate(order_id=oid, kind="as_visit", date=_d(3), source="beta_schedule"))
    db_session.commit()
    return order


def test_as_visit_day_detail_is_as_visit_card(db) -> None:
    from tests.support.construction_home_paths import _phone_site
    from foms.services.orders.schedule_row_kind import as_hides_main_flow

    order = _as_open_flow_order()
    assert as_hides_main_flow(order) is False  # 상태만 보면 AS 줄이 아니라고 나오는 집
    site = _phone_site(db, order, _d(3))
    assert site is not None, "AS 방문 날 상세가 빈 화면이면 안 된다"
    assert site["as_visit"] is True and site["stage"] == "AS 방문"
    assert "as_drawing_count" in site  # AS 도면 단추 · 도면 탭 값이 붙는다


def test_construction_day_detail_stays_construction(db) -> None:
    from tests.support.construction_home_paths import _phone_site

    order = _as_open_flow_order()
    site = _phone_site(db, order, _d(1))
    assert site is not None and not site.get("as_visit")


def test_day_row_kinds(db) -> None:
    order = _as_open_flow_order()
    assert day_row_kinds(db, order.id, _d(1)) == (True, False)
    assert day_row_kinds(db, order.id, _d(3)) == (False, True)
    assert day_row_kinds(db, order.id, _d(5)) is None
    assert day_row_kinds(db, order.id, "") is None
