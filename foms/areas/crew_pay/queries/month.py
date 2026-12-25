"""한 달 셈에 쓸 주문과 명세 줄을 DB 에서 읽는다."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import and_, func, or_

from foms.areas.crew_pay.schemas.line_types import CANCELLED_STATUSES
from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES, _SCHEDULE_KINDS
from foms.areas.crew_pay.service.adjust import WINDOW_MONTHS, months_around, shift_month
from foms.services.shipment_dashboard_helpers import shipment_dashboard_order_scope
from models import InstallerPayEntry, InstallerPayStatement, Order, OrderScheduleDate


def _month_orders(db: Any, first: date, last: date) -> list[Order]:
    ids = db.query(OrderScheduleDate.order_id).filter(
        OrderScheduleDate.kind.in_(_SCHEDULE_KINDS),
        OrderScheduleDate.date >= first.isoformat(),
        OrderScheduleDate.date <= last.isoformat(),
    )
    # 확정한 AS 줄은 방문일 칸이 지워져도 남는다 — 그 주문도 읽어야 운임 거리를 잰다(같은 쿼리 안 하위 쿼리).
    as_ids = db.query(InstallerPayEntry.order_id).filter(
        InstallerPayEntry.kind == "AS_VISIT",
        InstallerPayEntry.voided_at.is_(None),
        InstallerPayEntry.order_id.isnot(None),
        InstallerPayEntry.work_date >= first,
        InstallerPayEntry.work_date <= last,
    )
    return (
        db.query(Order)
        .filter(
            or_(Order.id.in_(ids), Order.id.in_(as_ids)),
            Order.active_filter(),
            shipment_dashboard_order_scope(),
            or_(Order.status.is_(None), Order.status.notin_(tuple(CANCELLED_STATUSES))),
        )
        .order_by(Order.id)
        .all()
    )


def _statements_by_month(db: Any, month: str) -> dict[str, list[InstallerPayStatement]]:
    rows = db.query(InstallerPayStatement).filter(InstallerPayStatement.month.in_(months_around(month))).all()  # 3
    out: dict[str, list[InstallerPayStatement]] = {}
    for row in rows:
        out.setdefault(row.month, []).append(row)
    return out


def _earlier_rows(db: Any, month: str) -> tuple[list, list]:
    """(이번 달 앞 마지막 마감 달의 합계 0 밑 행, 석 달보다 앞 달의 안 드린 행) — 쿼리 하나(7)."""
    Stmt = InstallerPayStatement
    latest = (db.query(func.max(Stmt.month))
              .filter(Stmt.month < month, Stmt.status.in_(tuple(CLOSED_STATUSES))).scalar_subquery())
    window_start = shift_month(month, -WINDOW_MONTHS)
    rows = db.query(Stmt).filter(or_(
        and_(Stmt.month == latest, Stmt.status.in_(tuple(CLOSED_STATUSES)), Stmt.gross < 0),
        and_(Stmt.month < window_start, Stmt.status == "CLOSED"),
    )).order_by(Stmt.month, Stmt.id).all()
    negative = [r for r in rows if int(r.gross or 0) < 0 and r.status in CLOSED_STATUSES]
    old_unpaid = [r for r in rows if r.month < window_start and r.status == "CLOSED"]
    return negative, old_unpaid
