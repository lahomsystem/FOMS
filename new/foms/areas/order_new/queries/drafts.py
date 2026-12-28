"""쓰다 만 주문을 저장하고 다시 읽는다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import OrderDraft


def get_draft(
    db: Session, user_id: int, draft_key: str, *, for_update: bool = False
) -> OrderDraft | None:
    """그 사람의 초안을 찾는다. 없으면 ``None``. ``for_update`` 를 켜면 줄을 잠근다."""
    if not draft_key or not draft_key.strip():
        return None
    query = db.query(OrderDraft).filter(
        OrderDraft.user_id == user_id,
        OrderDraft.draft_key == draft_key.strip(),
    )
    if for_update:
        query = query.with_for_update()
    return query.one_or_none()


def delete_draft(db: Session, user_id: int, draft_key: str) -> bool:
    """그 사람의 초안을 지운다. 지운 것이 있으면 참."""
    row = get_draft(db, user_id, draft_key)
    if row is None:
        return False
    db.delete(row)
    db.flush()
    return True
