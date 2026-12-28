"""도면 고치기에 나오는 사람을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from models import User


def read_user(db: Any, user_id: int) -> Optional[User]:
    """그 번호의 직원. 같은 세션에 이미 읽어 둔 사람이면 다시 묻지 않는다."""
    return db.get(User, user_id)
