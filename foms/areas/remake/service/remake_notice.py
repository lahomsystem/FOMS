"""remake_notice.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.remake.queries.remake_notice import _room, message_text


def notify_cancelled(db: Any, order: Any, *, no: int, items: Iterable[str]) -> None:
    """잘못 접수한 재시공을 취소했다 — 접수 글을 받은 도면방 · 담당 개인방에만 알린다(ERP 알림은 없다)."""
    _room(db, order, message_text(order, no=no, items=list(items or ()), what="잘못 접수해 취소했습니다"))
