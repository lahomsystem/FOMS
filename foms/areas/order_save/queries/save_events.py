"""저장한 뒤 바뀐 내역을 적고 다른 팀에 알린다 — DB 를 읽고 쓰는 곳."""

from typing import Optional, Tuple

from flask import session
from sqlalchemy.orm import Session

from models import User


def _actor_name(db: Session) -> Tuple[Optional[int], str]:
    """세션 사용자 id·표시명."""
    user_id = session.get('user_id')
    if not user_id:
        return None, session.get('username') or 'SYSTEM'
    user = db.query(User).filter(User.id == user_id).first()
    name = (user.name if user and getattr(user, 'name', None) else None) or session.get('username') or 'SYSTEM'
    return int(user_id), str(name)
