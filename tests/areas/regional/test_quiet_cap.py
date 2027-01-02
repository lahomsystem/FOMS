"""지방 · 수납장 주문판이 상한에 걸릴 때 남기는 기록을 옛 코드와 견준다."""
from __future__ import annotations

import logging

import pytest

from db import db_session
from foms.areas.regional.queries.orders import _fetch_legacy_dashboard_orders as new_fetch
from foms.web.measurement.dashboard import _fetch_legacy_dashboard_orders as old_fetch
from models import Order


@pytest.mark.parametrize("count, cap", [(0, 1), (1, 1), (2, 1), (3, 2), (3, 3), (3, 4)])
def test_cut_at_the_cap_and_say_so(app, caplog, count, cap):  # noqa: ARG001
    for number in range(count):
        db_session.add(Order(received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000",
                             address="서울 강남구 1", product="붙박이장", status="RECEIVED", notes=str(number)))
    db_session.commit()
    seen = []
    for fetch in (old_fetch, new_fetch):
        caplog.clear()
        query = db_session.query(Order).order_by(Order.id.desc())
        rows = fetch(query, label="지방 대시보드", cap=cap)
        seen.append(([row.id for row in rows],
                     [(r.levelno, r.getMessage()) for r in caplog.records if r.levelno >= logging.WARNING]))
    assert seen[1] == seen[0]
    assert len(seen[0][1]) == (1 if count > cap else 0)
