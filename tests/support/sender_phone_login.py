"""보내는 번호가 있는 시험 로그인(복사본을 모았다)."""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User


def login_with_sender_phone(client, username, role='STAFF', sender_phone=None) -> int:
    """CS 팀 사용자(보내는 번호 선택)를 만들어 로그인시키고 id 를 돌려준다."""
    user = User(username=username, password=generate_password_hash('pw'),
                role=role, team='CS', name=username, is_active=True,
                sender_phone=sender_phone)
    db_session.add(user)
    db_session.commit()
    uid = user.id
    with client.session_transaction() as sess:
        sess['user_id'] = uid
        sess['username'] = username
        sess['role'] = role
    return uid
