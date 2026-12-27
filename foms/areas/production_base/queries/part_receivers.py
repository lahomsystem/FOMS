"""알람을 받을 사람을 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from models import User


def receiver(db: Any, uid: Any) -> Optional[User]:
    """받는 사람 한 줄, 없는 계정이면 None. 그사이 꺼진 계정을 놓치지 않게, 세션에 이미 있어도 다시 읽는다."""
    return db.query(User).filter(User.id == uid).populate_existing().one_or_none()
