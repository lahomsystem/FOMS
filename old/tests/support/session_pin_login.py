"""로그인 라우트와 같은 세션 값 심기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

from foms.services.security.session_guard import pin_session


def login_pinned(client, user) -> None:
    """pin_session 까지 포함해 세션을 심는다(세션 끊기 판정이 실제로 돈다)."""
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
        pin_session(sess, user)
