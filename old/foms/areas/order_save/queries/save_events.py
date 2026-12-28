"""저장한 뒤 바뀐 내역을 적고 다른 팀에 알린다 — DB 를 읽고 쓰는 곳."""

from typing import Any, Optional, Tuple

from sqlalchemy.orm import Session

from models import User


def read_actor_name(db: Session, user_id: Any, username: Optional[str]) -> Tuple[Optional[int], str]:
    """로그인한 사람의 번호 · 표시 이름.

    Args:
        db: 세션.
        user_id: 로그인한 사람 번호(세션 값 그대로).
        username: 로그인 아이디. 사용자 줄에 이름이 없을 때 쓴다.
    """
    if not user_id:
        return None, username or 'SYSTEM'
    user = db.query(User).filter(User.id == user_id).first()
    name = (user.name if user and getattr(user, 'name', None) else None) or username or 'SYSTEM'
    return int(user_id), str(name)
