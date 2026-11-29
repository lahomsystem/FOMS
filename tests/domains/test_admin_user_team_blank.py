"""관리자 계정 저장의 '팀 없음' — 빈 글자 대신 NULL, 헛바뀜으로 세션을 끊지 않는다(2026-11-29 사장님 '고치기').

옛 동작: 사용자 수정 · 추가가 폼의 '팀 없음'(``value=""``)을 빈 글자 ``''`` 로 저장했다. 가입 · 승인은 NULL 이라
팀이 NULL 인 계정을 아무것도 안 바꾸고 저장해도 ``(role, team)`` 견줌이 ``None != ''`` 을 팀 바뀜으로 보고
SESSION-REVOKE-01 이 그 직원 세션을 끊었다(감사에도 ``team 미지정→미지정`` 줄).

고친 뒤: '팀 없음' = NULL 하나. 이미 ``''`` 로 저장된 계정도 같은 '팀 없음'으로 견준다. 역할 · 팀이 실제로
바뀌면 지금처럼 세션을 끊는다(대조군).
"""

from __future__ import annotations

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from models import SecurityLog, User

_STRONG_PW = "Abcdef12"


def _make_user(username, *, role="STAFF", team=None):
    user = User(username=username, password=generate_password_hash(_STRONG_PW), role=role, team=team,
                name=f"{username}-name", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def _login(client, user_id):
    fresh = db_session.get(User, user_id)
    with client.session_transaction() as sess:
        sess["user_id"] = fresh.id
        sess["username"] = fresh.username
        sess["role"] = fresh.role


def _save(client, target_id, *, role="STAFF", team=""):
    resp = client.post(f"/admin/users/edit/{target_id}", data={
        "username": db_session.get(User, target_id).username,
        "name": f"{db_session.get(User, target_id).username}-name",
        "role": role,
        "team": team,
        "is_active": "on",
    }, follow_redirects=False)
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    db_session.expire_all()
    return db_session.get(User, target_id)


def _edit_messages(target_id):
    db_session.expire_all()
    return [row.message for row in db_session.query(SecurityLog).order_by(SecurityLog.id)
            if f"사용자 #{target_id} " in (row.message or "")]


@pytest.fixture
def admin(client):
    admin_id = _make_user("teamblank-admin", role="ADMIN")
    _login(client, admin_id)
    return admin_id


def test_null_team_saved_unchanged_keeps_null_and_session(client, admin):
    """① 팀 NULL 계정을 그대로 저장 → 팀 NULL · session_version 그대로 · 팀 바뀜 감사 줄 없음."""
    target_id = _make_user("teamblank-null")
    before_version = db_session.get(User, target_id).session_version or 0

    saved = _save(client, target_id, team="")

    assert saved.team is None
    assert (saved.session_version or 0) == before_version
    assert _edit_messages(target_id) == [f"사용자 #{target_id} 정보 수정"]


def test_blank_team_saved_unchanged_keeps_session(client, admin):
    """② 이미 '' 로 저장된 계정을 그대로 저장 → 세션 안 끊김 · 팀 바뀜 감사 줄 없음(NULL 로 맞춰 저장)."""
    target_id = _make_user("teamblank-empty", team="")
    before_version = db_session.get(User, target_id).session_version or 0

    saved = _save(client, target_id, team="")

    assert saved.team is None
    assert (saved.session_version or 0) == before_version
    assert _edit_messages(target_id) == [f"사용자 #{target_id} 정보 수정"]


def test_add_user_without_team_stores_null(client, admin):
    """③ 추가할 때 팀 없음 → NULL(가입 · 승인과 같은 값)."""
    resp = client.post("/admin/users/add", data={
        "username": "teamblank-new",
        "password": _STRONG_PW,
        "name": "새 직원",
        "role": "STAFF",
        "team": "",
    }, follow_redirects=False)
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    db_session.expire_all()
    created = db_session.query(User).filter(User.username == "teamblank-new").one()
    assert created.team is None


@pytest.mark.parametrize("start_team", [None, ""])
def test_real_team_change_still_revokes_session(client, admin, start_team):
    """④ 대조군: 팀을 실제로 바꾸면(팀 없음 → CS) 세션을 끊고 감사 줄이 남는다."""
    target_id = _make_user(f"teamblank-move-{start_team is None}", team=start_team)
    before_version = db_session.get(User, target_id).session_version or 0

    saved = _save(client, target_id, team="CS")

    assert saved.team == "CS"
    assert (saved.session_version or 0) == before_version + 1
    assert _edit_messages(target_id) == [f"사용자 #{target_id} 수정: team 미지정→CS"]


def test_team_cleared_still_revokes_session(client, admin):
    """④ 대조군: 팀을 비우면(CS → 팀 없음) 세션을 끊고 NULL 로 저장, 감사 줄이 남는다."""
    target_id = _make_user("teamblank-clear", team="CS")
    before_version = db_session.get(User, target_id).session_version or 0

    saved = _save(client, target_id, team="")

    assert saved.team is None
    assert (saved.session_version or 0) == before_version + 1
    assert _edit_messages(target_id) == [f"사용자 #{target_id} 수정: team CS→미지정"]


def test_role_change_with_null_team_still_revokes_session(client, admin):
    """④ 대조군: 팀은 그대로(팀 없음)인데 역할을 바꾸면 세션을 끊고 감사 줄이 남는다."""
    target_id = _make_user("teamblank-role")
    before_version = db_session.get(User, target_id).session_version or 0

    saved = _save(client, target_id, role="MANAGER", team="")

    assert saved.role == "MANAGER"
    assert saved.team is None
    assert (saved.session_version or 0) == before_version + 1
    assert _edit_messages(target_id) == [f"사용자 #{target_id} 수정: role STAFF→MANAGER"]
