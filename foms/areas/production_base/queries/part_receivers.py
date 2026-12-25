"""part_receivers.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from models import User


def receiver(db: Any, uid: Any) -> Optional[User]:
    """받는 사람 한 줄(쿼리 1 — 없는 계정이면 None). 세션에 이미 든 행이어도 다시 읽는다(그사이 꺼진 계정을 놓치지 않게)."""
    return db.query(User).filter(User.id == uid).populate_existing().one_or_none()
