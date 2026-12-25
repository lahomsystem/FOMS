"""위험한 작업의 승인 요청을 찾는다."""

from __future__ import annotations

from sqlalchemy.orm import Session, scoped_session

from models import OpsApprovalRequest


def find_approval(db: Session | scoped_session, approval_id: str) -> OpsApprovalRequest | None:
    """번호로 승인 요청 한 건을 찾는다."""
    return db.query(OpsApprovalRequest).filter(OpsApprovalRequest.id == approval_id).one_or_none()
