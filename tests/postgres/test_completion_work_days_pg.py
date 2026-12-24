"""완료 탭 '미완료로 다녀온 날' 줄 — PostgreSQL 의 미리 거르기가 못 한 날 · 재시공 줄을 빠뜨리지 않는다."""
from __future__ import annotations

import datetime
from typing import Any

from models import Order
from tests.support.completion_paths import load_work_days

TODAY = datetime.date(2026, 12, 16)


def _order(session: Any, sd: dict[str, Any]) -> Order:
    order = Order(received_date="2026-11-01", customer_name="시험손님가", phone="010-0000-0000", address="서울 어딘가 1",
                  product="시험장", status="AS_COMPLETED", is_erp_order=True, structured_data=sd)
    session.add(order)
    session.flush()
    return order


def test_orders_with_only_one_kind_of_record_keep_their_rows(pg_session):
    """방문 줄이 없고 못 한 날 기록만, 또는 재시공 기록만 든 주문도 줄이 나온다."""
    fail = _order(pg_session, {"construction_fail_history": [
        {"id": None, "failed_at": "2026-12-08T02:00:00", "failed_by": "시험기사가", "reason": "site_issue"}]})
    remade = _order(pg_session, {"schedule": {"construction": {"date": "2026-12-02"}}, "remake": {"cycles": [
        {"cycle_id": "c1", "no": 1, "status": "OPEN", "opened_at": "2026-12-10T08:00:00", "opened_by": "시험접수갑"}]}})
    nothing = _order(pg_session, {"parties": {}})
    scope = pg_session.query(Order).filter(Order.id.in_([fail.id, remade.id, nothing.id]))
    rows = load_work_days(pg_session, scope, today=TODAY, period="", view_url=lambda key: key)
    assert sorted({r["order_id"] for r in rows}) == sorted([fail.id, remade.id])
