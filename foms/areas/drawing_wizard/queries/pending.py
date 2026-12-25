"""도면 마법사 임시본에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from models import DrawingWizardPending


def get_pending(
    session: Session, pending_id: int, *, for_update: bool = False
) -> Optional[DrawingWizardPending]:
    """pending 1건을 조회한다(``for_update`` 면 ``FOR UPDATE`` 락). 없으면 None."""
    query = session.query(DrawingWizardPending).filter(
        DrawingWizardPending.id == pending_id)
    if for_update:
        query = query.with_for_update()
    return query.one_or_none()
