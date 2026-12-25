"""주문을 올리기 전에 고객에게 보낼 알림을 준비하고 보낸 것을 적는다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from foms.core.db import get_db
from models import OrderDraft


def _load_draft(draft_key: str, uid: int, *, for_update: bool = False) -> OrderDraft | None:
    """**소유자 본인의** 초안 1건을 읽는다(남의 draft_key 로는 절대 발송되지 않는다).

    Args:
        draft_key: 초안 키.
        uid: 로그인 사용자 id.
        for_update: 참이면 행 잠금(``FOR UPDATE``)까지 잡는다 — 발송 경로에서 읽기·전송·
            이력 기록이 다른 요청과 섞이지 않게 한다(SQLite 는 이 절을 무시한다).

    Returns:
        초안 행. 없거나 남의 것이면 ``None``.
    """
    key = (draft_key or "").strip()
    if not key:
        return None
    query = get_db().query(OrderDraft).filter(
        OrderDraft.user_id == uid,
        OrderDraft.draft_key == key,
    )
    if for_update:
        query = query.with_for_update()
    return query.one_or_none()
