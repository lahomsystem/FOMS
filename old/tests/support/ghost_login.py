"""네이버 유령 주문 시험 로그인 — `login_new_user` 에 아이디 · 이름 규칙만 얹었다."""
from __future__ import annotations

from models import User
from tests.support.session_login import login_new_user


def login_ghost_user(client, uid: str, *, role: str = "ADMIN") -> User:
    """`gmeas_<역할>_<uid>` 사용자(CS 팀)를 만들어 로그인시킨다."""
    return login_new_user(client, f"gmeas_{role.lower()}_{uid}", role, "CS",
                          name=f"{role} 사용자", returns="user")
