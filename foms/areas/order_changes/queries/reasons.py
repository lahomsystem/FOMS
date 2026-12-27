"""바꾼 까닭과, 까닭을 붙일 때 보는 기록을 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import func

from models import OrderChangeReason, OrderFieldChange, SecurityLog


def field_changes_of_set(db: Any, change_set_id: str) -> list[OrderFieldChange]:
    """한 번 저장할 때 바뀐 칸들을 읽는다."""
    return (
        db.query(OrderFieldChange)
        .filter(OrderFieldChange.change_set_id == change_set_id)
        .limit(200)
        .all()  # perf-ok: 저장 한 번 분량이라 많지 않다
    )


def reason_of_set(db: Any, change_set_id: str) -> OrderChangeReason | None:
    """그 저장에 이미 적힌 까닭을 읽는다."""
    return (
        db.query(OrderChangeReason)
        .filter(OrderChangeReason.change_set_id == change_set_id)
        .first()
    )


def reasons_of_sets(db: Any, change_set_ids: list[str]) -> list[OrderChangeReason]:
    """저장 여러 번에 적힌 까닭을 한 번에 읽는다."""
    return (
        db.query(OrderChangeReason)
        .filter(OrderChangeReason.change_set_id.in_(change_set_ids))
        .all()  # perf-ok: 한 번에 묶어 읽는다
    )


def reason_counts_since(db: Any, since: datetime.datetime) -> list[Any]:
    """그때부터 적힌 까닭을 종류별로 센다."""
    return (
        db.query(OrderChangeReason.reason_code, func.count(OrderChangeReason.id))
        .filter(OrderChangeReason.created_at >= since)
        .group_by(OrderChangeReason.reason_code)
        .all()  # perf-ok: ix_order_change_reasons_code_time
    )


def count_saves_asking_reason(db: Any, since: datetime.datetime) -> int | None:
    """그때부터 까닭을 물어야 했던 저장을 센다. 저장할 때 감사 기록에 남긴 표시로 센다."""
    return (
        db.query(func.count(SecurityLog.id))
        .filter(SecurityLog.action == 'ORDER_STRUCTURED_SAVED')
        .filter(SecurityLog.timestamp >= since)
        # as_boolean 은 PostgreSQL 과 SQLite 에서 같은 뜻으로 풀린다(astext 는 PostgreSQL 에서만 된다).
        .filter(SecurityLog.detail['reason_required'].as_boolean().is_(True))
        .scalar()
    )
