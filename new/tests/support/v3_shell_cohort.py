"""폰 · 태블릿 v3 셸 시험 도우미 — 코호트 로그인과 조각 본문 가져오기(여러 파일에 같게 복사돼 있었다)."""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from db import db_session
from models import User
from tests.support.frame_paths import with_old_tags


def login_cohort_admin(client, monkeypatch, username: str, *, cohort: bool = True) -> None:
    """ADMIN(CS 팀)을 만들어 로그인시키고, v2 모바일 코호트에 넣거나(cohort=True) 뺀다."""
    user = User(username=username, password=generate_password_hash("x"), role="ADMIN", team="CS",
                name=username, is_active=True)
    db_session.add(user)
    db_session.commit()
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id) if cohort else "9999999")
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role


def fragment_body(client, path: str, cookies: dict[str, str], headers: dict[str, str]) -> str:
    """쿠키를 심고 `?view=fragment` 로 조각을 받아 본문을 돌려준다(200 이 아니면 실패)."""
    for name, value in cookies.items():
        client.set_cookie(name, value, domain="localhost")
    response = client.get(f"{path}?view=fragment", headers=headers)
    assert response.status_code == 200, f"{path} -> {response.status_code}"
    return with_old_tags(response.get_data(as_text=True))
