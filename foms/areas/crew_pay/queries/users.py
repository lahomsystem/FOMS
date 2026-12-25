"""문의에 쓸 사람 이름과 알림 받을 사람을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, List

from foms.services.settlement_channel_access import is_accounting_or_admin
from models import User


def names_by_user(db: Any, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(User.id, User.name).filter(User.id.in_(ids)).all()
    return {int(uid): str(name or "") for uid, name in rows}


def desk_user_ids(db: Any) -> List[int]:
    """문의를 받는 사람 — 정산 화면을 열 수 있는 켜진 회계팀 · 관리자(정산 게이트 ``is_accounting_or_admin`` 그대로)."""
    users = db.query(User).filter(User.is_active.is_(True)).order_by(User.id).all()
    return [int(u.id) for u in users if is_accounting_or_admin(u)]
