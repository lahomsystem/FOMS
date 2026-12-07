"""주문 이벤트 · 보안 로그 · 필드 변경 원장 조회 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations

from db import db_session
from models import OrderEvent, OrderFieldChange, SecurityLog


def admin_override_events(order_id: int) -> list[OrderEvent]:
    """주문에 남은 ``ADMIN_OVERRIDE_USED`` 이벤트 전부."""
    return (
        db_session.query(OrderEvent)
        .filter(OrderEvent.order_id == order_id,
                OrderEvent.event_type == "ADMIN_OVERRIDE_USED")
        .all()
    )


def order_events(order_id: int, event_type: str) -> list[OrderEvent]:
    """주문에 남은 해당 종류의 이벤트 전부."""
    return (
        db_session.query(OrderEvent)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == event_type)
        .all()
    )


def security_logs(action: str, order_id: int) -> list[SecurityLog]:
    """해당 행동 · 주문의 보안 로그를 id 순으로(세션을 비운 뒤 다시 읽는다)."""
    db_session.expire_all()
    return (
        db_session.query(SecurityLog)
        .filter(SecurityLog.action == action, SecurityLog.target_id == order_id)
        .order_by(SecurityLog.id.asc())
        .all()
    )


def field_change_ledger(oid, path):
    """주문의 해당 경로 필드 변경 원장을 id 순으로(세션을 비운 뒤 다시 읽는다)."""
    db_session.expire_all()
    return (
        db_session.query(OrderFieldChange)
        .filter(OrderFieldChange.order_id == oid, OrderFieldChange.path == path)
        .order_by(OrderFieldChange.id)
        .all()
    )
