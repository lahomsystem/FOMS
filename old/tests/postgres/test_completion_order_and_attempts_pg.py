"""완료 목록의 차례와 시공 기록 고르기 — 실제 PostgreSQL 에서만 확인할 수 있는 것.

SQLite 는 내림차순에서 빈 시공일을 저절로 뒤에 두고, 주문 하나에 시공 기록을 한 건만 받는다.
"""
from __future__ import annotations

import datetime

from models import Order, OrderConstructionAttempt
from tests.support.area_paths import AreaPaths

_PATHS = AreaPaths("completion", {
    "load_completion_orders": (
        "foms.api.cs.dashboard:_load_completion_orders",
        "foms.areas.completion.service.search:load_completion_orders",
    ),
    "latest_attempts": (
        "foms.services.cs.completion_feed:latest_attempts",
        "foms.areas.completion.service.feed:latest_attempts",
    ),
}, {}, {})

TODAY = datetime.date(2026, 12, 16)


def _order(pg_session, day: str | None, status: str = "CS") -> int:
    order = Order(
        received_date="2026-12-01", customer_name="시험손님가", phone="010-0000-0000",
        address="서울 어딘가 1", product="시험장", status=status, is_erp_order=True,
        erp_construction_date=day, structured_data={},
    )
    pg_session.add(order)
    pg_session.flush()
    return order.id


def _attempt(pg_session, order_id: int, note: str, completed_at: datetime.datetime | None) -> None:
    pg_session.add(OrderConstructionAttempt(
        order_id=order_id, status="COMPLETED" if completed_at else "IN_PROGRESS",
        completion_note=note, completed_at=completed_at,
    ))
    pg_session.flush()


def _found(pg_session, period: str, mine: list[int]) -> list[int]:
    load = _PATHS.get("load_completion_orders")
    return [order.id for order in load(pg_session, period=period, today=TODAY) if order.id in mine]


def test_orders_without_a_construction_day_come_last(pg_session) -> None:
    """빈 시공일이 앞서면 최근 시공한 집이 읽는 줄 수 밖으로 밀린다."""
    undated = _order(pg_session, None)
    earlier = _order(pg_session, "2026-10-01")
    later = _order(pg_session, "2026-10-02")
    same_day = _order(pg_session, "2026-10-02")
    assert _found(pg_session, "older", [undated, earlier, later, same_day]) == [same_day, later, earlier, undated]


def test_undated_open_as_comes_after_dated_recent_orders(pg_session) -> None:
    undated_as = _order(pg_session, None, status="AS_RECEIVED")
    dated = _order(pg_session, "2026-12-01")
    assert _found(pg_session, "recent", [undated_as, dated]) == [dated, undated_as]


def test_latest_finished_attempt_wins_for_each_order(pg_session) -> None:
    first, second, unasked = (_order(pg_session, "2026-12-14") for _ in range(3))
    _attempt(pg_session, first, "  나중 메모  ", datetime.datetime(2026, 12, 15, 5, 0))
    _attempt(pg_session, first, "먼저 메모", datetime.datetime(2026, 12, 14, 5, 0))
    _attempt(pg_session, first, "아직 안 끝남", None)
    _attempt(pg_session, second, "둘째 집", datetime.datetime(2026, 12, 13, 23, 30))
    _attempt(pg_session, unasked, "묻지 않은 집", datetime.datetime(2026, 12, 14, 5, 0))
    assert _PATHS.get("latest_attempts")(pg_session, [first, second]) == {
        first: {"completed_at": "2026-12-15 14:00", "completion_note": "나중 메모"},
        second: {"completed_at": "2026-12-14 08:30", "completion_note": "둘째 집"},
    }
    assert _PATHS.get("latest_attempts")(pg_session, []) == {}
