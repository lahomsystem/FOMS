"""ADMIN(CS 팀) 사용자를 앱 안에서 만들고 /login 폼으로 로그인하는 도우미 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

from werkzeug.security import generate_password_hash


def seed_admin(app, username: str) -> int:
    """ADMIN 사용자가 없으면 만들고 id 를 돌려준다(비밀번호 'admin')."""
    from db import db_session
    from models import User

    with app.app_context():
        row = db_session.query(User).filter_by(username=username).first()
        if row is None:
            row = User(
                username=username,
                password=generate_password_hash("admin"),
                role="ADMIN",
                team="CS",
                name=username,
            )
            db_session.add(row)
            db_session.commit()
        return int(row.id)


def login_form(client, username: str) -> None:
    client.post(
        "/login",
        data={"username": username, "password": "admin"},
        follow_redirects=True,
    )
