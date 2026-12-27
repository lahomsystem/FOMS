"""제안 알림을 받을 사람을 읽는다 — DB 를 읽는 곳."""

from __future__ import annotations

from typing import Any, Iterable

from models import User


# ── 받는 사람 ────────────────────────────────────────────────────────────
def users_by_id(session: Any, ids: Iterable[int]) -> dict[int, Any]:
    """번호 → 사용자 줄(한 질의 — 없는 번호는 빠진다)."""
    wanted = sorted({int(uid) for uid in ids})
    return {int(user.id): user for user in session.query(User).filter(User.id.in_(wanted)).all()} if wanted else {}
