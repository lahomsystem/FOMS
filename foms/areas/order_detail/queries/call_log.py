"""고객과 통화한 것을 주문에 적는다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from flask import session

from models import User


def _resolve_by_name(db: Any, user_id: Optional[int]) -> str:
    """세션 사용자 표시명(없으면 username, 그래도 없으면 SYSTEM)."""
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    if user and getattr(user, "name", None):
        return user.name
    return session.get("username") or "SYSTEM"
