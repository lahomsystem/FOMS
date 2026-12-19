"""/api/orders(달력 응답) 질의 수 계약 — 주문 수가 늘어도 질의 수는 늘지 않는다.

예전에는 ``defer(Order.options)`` 로 미뤄 놓고 응답에서 ``options`` 를 읽어 주문마다
SELECT 가 하나씩 나갔다. 응답에 ``options`` 가 있으므로 미루지 않고 처음부터 읽는다.
"""
from __future__ import annotations

from functools import partial

from db import db_session
from models import Order
from tests.support.query_count import count_queries as _count_queries
from tests.support.session_login import login_admin_user

_login_admin = partial(login_admin_user, username="cal_qc_admin", name="달력담당", password="x")


def _seed(idx: int) -> None:
    db_session.add(
        Order(
            received_date="2026-06-01",
            customer_name=f"주문{idx}",
            phone=f"010-1111-{idx:04d}",
            address=f"서울시 달력구 {idx}",
            product="싱크대",
            options=f"옵션{idx}",
            status="RECEIVED",
            measurement_date="2026-06-02",
            manager_name="달력담당",
        )
    )
    db_session.commit()


def _get(client):
    return client.get("/api/orders?start=2026-05-01&end=2026-07-01")


def test_calendar_orders_keeps_options_and_has_no_per_row_query(client):
    _login_admin(client)
    for i in range(3):
        _seed(i)
    _get(client)  # warmup
    resp_small, q_small = _count_queries(lambda: _get(client))

    for i in range(100, 109):  # +9 -> 12건
        _seed(i)
    resp_big, q_big = _count_queries(lambda: _get(client))

    assert resp_small.status_code == 200 and resp_big.status_code == 200
    events = resp_big.get_json()
    assert len(events) == 12
    options = {e["extendedProps"]["options"] for e in events}
    assert "옵션100" in options  # 응답 모양 유지(options 포함)
    assert q_big - q_small <= 1, f"주문별 질의 회귀: small={q_small}, big={q_big}"
