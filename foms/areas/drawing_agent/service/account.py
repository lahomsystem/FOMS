"""AI 도면팀원 계정의 규칙."""

from __future__ import annotations

import secrets

from foms.services.security.password_policy import hash_password
from models import User

AGENT_USERNAME = 'ai-drawing-agent'
AGENT_NAME = 'AI 도면팀원'


def ensure_agent_user(db) -> User:
    """계정을 찾고, 없으면 만든다(flush 만 — 커밋은 부르는 쪽)."""
    user = db.query(User).filter(User.username == AGENT_USERNAME).first()
    if user is not None:
        return user
    user = User(
        username=AGENT_USERNAME,
        password=hash_password(secrets.token_urlsafe(48)),
        name=AGENT_NAME,
        role='VIEWER',
        team=None,
        is_active=False,
    )
    db.add(user)
    db.flush()
    return user
