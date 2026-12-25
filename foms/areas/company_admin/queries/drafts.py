"""안내는 보냈는데 아직 주문이 되지 않은 초안을 읽는다."""

from __future__ import annotations

from collections.abc import Collection

from sqlalchemy.orm import Session, scoped_session

from foms.services.order_draft_service import has_send_history_clause
from models import OrderDraft, User

__all__ = ["find_unregistered_draft", "list_authors", "list_sent_drafts"]


def list_sent_drafts(db: Session | scoped_session, limit: int) -> list[OrderDraft]:
    """발송 기록이 있는 미등록 초안을 새것부터 ``limit`` 건까지 읽는다. 보내다 실패한 기록만 있는 초안도 들어 있다."""
    return (
        db.query(OrderDraft)
        .filter(OrderDraft.order_id.is_(None), has_send_history_clause())
        .order_by(OrderDraft.id.desc())
        .limit(limit)
        .all()
    )


def find_unregistered_draft(db: Session | scoped_session, draft_id: int) -> OrderDraft | None:
    """번호로 초안 한 건을 찾는다. 이미 주문이 된 초안은 찾지 않는다."""
    return (
        db.query(OrderDraft)
        .filter(OrderDraft.id == draft_id, OrderDraft.order_id.is_(None))
        .one_or_none()
    )


def list_authors(db: Session | scoped_session, user_ids: Collection[int]) -> dict[int, User]:
    """사용자 번호 → 사용자."""
    if not user_ids:
        return {}
    return {user.id: user for user in db.query(User).filter(User.id.in_(user_ids)).all()}
