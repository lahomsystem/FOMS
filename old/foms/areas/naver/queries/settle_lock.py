"""정산 동기화가 한 번에 하나만 돌게 잠근다."""

from __future__ import annotations

from contextlib import AbstractContextManager

from sqlalchemy.orm import Session

from foms.core.db import hold_lock


def settle_sync_lock(session: Session) -> AbstractContextManager[bool]:
    """정산 동기화 잠금. ``with`` 로 쥐면 True, 다른 곳이 쥐고 있으면 기다리지 않고 False 를 준다.

    도는 중간에 commit 해도 풀리지 않도록, 일하는 세션과 다른 연결로 쥔다.
    """
    return hold_lock(session, "naver_settle_sync")
