"""감사 공백 시험 도우미 — 변경 원장과 보안 로그 조회(복사본을 모았다)."""

from __future__ import annotations

from db import db_session
from models import OrderFieldChange, SecurityLog


def ledger(oid, path=None):
    """주문의 필드 변경 원장을 id 순으로 돌려준다(path 를 주면 그 칸만)."""
    db_session.expire_all()
    query = db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == oid)
    if path is not None:
        query = query.filter(OrderFieldChange.path == path)
    return query.order_by(OrderFieldChange.id).all()


def latest_log(action):
    """해당 action 의 가장 최근 보안 로그 한 줄."""
    db_session.expire_all()
    return (
        db_session.query(SecurityLog)
        .filter(SecurityLog.action == action)
        .order_by(SecurityLog.id.desc())
        .first()
    )
