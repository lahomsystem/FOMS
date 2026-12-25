"""사용자 관리에서 꼭 지켜야 하는 것. 지금 켜진 코드에 대고 본다(옛 코드로도, 새 코드로도 돌린다)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from werkzeug.security import check_password_hash

from db import db_session
from models import PasswordResetRequest, SecurityLog, User
from tests.support import company_admin_people as people
from tests.support.session_pin_login import login_pinned

LIST = "/admin/users"
FORM = {"username": "worker", "name": "고친이름", "role": "STAFF", "team": "SALES", "is_active": "on"}


@pytest.fixture(autouse=True)
def _fresh_limits(app):
    for limiter in app.extensions.get("limiter", set()):
        limiter.reset()


@pytest.fixture
def boss(client) -> int:
    """로그인한 관리자."""
    return _login(client, people.add_admin())


def _login(client, user_id: int) -> int:
    login_pinned(client, db_session.get(User, user_id))
    return user_id


def _user(user_id: int) -> User | None:
    db_session.remove()
    return db_session.get(User, user_id)


def _logs(action: str) -> list[SecurityLog]:
    return db_session.query(SecurityLog).filter_by(action=action).all()


def _notices(client) -> list[str]:
    with client.session_transaction() as session:
        return [text for _kind, text in session.pop("_flashes", [])]


# --- 누가 들어올 수 있나 --------------------------------------------------------

OUTSIDERS: dict[str, dict[str, Any]] = {
    "manager": {"role": "MANAGER", "team": "CS"},
    "staff": {"role": "STAFF", "team": "SALES"},
    "viewer": {"role": "VIEWER", "team": None},
}


def _every_request(worker: int, waiting: int, reset: int) -> list[tuple[str, str, dict[str, str]]]:
    return [
        ("GET", LIST, {}),
        ("GET", f"{LIST}/add", {}),
        ("POST", f"{LIST}/add", {**FORM, "username": "sneaky", "password": people.PASSWORD}),
        ("GET", f"{LIST}/edit/{worker}", {}),
        ("POST", f"{LIST}/edit/{worker}", FORM),
        ("POST", f"{LIST}/delete/{worker}", {}),
        ("POST", f"{LIST}/approve/{waiting}", {"role": "ADMIN"}),
        ("POST", f"{LIST}/reject/{waiting}", {}),
        ("POST", f"/admin/password-reset/{reset}/handle", {"action": "done"}),
        ("GET", "/admin", {}),
        ("GET", "/admin/sent-unregistered-drafts", {}),
        ("POST", "/admin/sent-unregistered-drafts/1/discard", {}),
        ("GET", "/admin/team-menus", {}),
        ("POST", "/admin/team-menus/save", {"team": "CS", "base_version": "0"}),
    ]


@pytest.mark.parametrize("who", [*OUTSIDERS, "partner", "nobody"])
def test_only_admins_reach_user_management(client, who):
    people.add_admin()
    worker, waiting = people.add_person("worker"), people.add_waiting()
    reset = people.add_reset_request(worker)
    if who == "partner":
        _login(client, people.add_partner())
    elif who in OUTSIDERS:
        _login(client, people.add_person(who, **OUTSIDERS[who]))
    for method, url, form in _every_request(worker, waiting, reset):
        response = client.open(url, method=method, data=form or None)
        assert response.status_code in (302, 401, 403, 404), url
        assert "worker 가짜" not in response.get_data(as_text=True)
    assert _user(worker).name == "worker 가짜" and _user(worker).is_active
    assert _user(waiting).approval_status == "PENDING"
    assert db_session.get(PasswordResetRequest, reset).status == "PENDING"
    assert db_session.query(User).filter_by(username="sneaky").count() == 0


@pytest.mark.parametrize("path", ["delete/{0}", "approve/{0}", "reject/{0}"])
def test_actions_do_not_answer_to_get(client, boss, path):
    assert client.get(f"{LIST}/{path.format(people.add_waiting())}").status_code == 405


# --- 지우기 -------------------------------------------------------------------


def test_admin_cannot_delete_oneself(client, boss):
    people.add_admin("second")
    client.post(f"{LIST}/delete/{boss}")
    assert _notices(client) == ["자신의 계정은 삭제할 수 없습니다."] and _user(boss).is_active


def test_last_admin_cannot_be_deleted(client, boss, monkeypatch):
    """누른 사람이 들어온 바로 뒤에 관리자에서 내려와, 저장된 관리자가 한 명만 남은 때."""
    last = people.add_admin("last")
    db_session.get(User, boss).role = "MANAGER"
    db_session.commit()
    for place in ("foms.web.auth.routes", "foms.core.access"):
        monkeypatch.setattr(f"{place}.get_request_user", lambda _id: SimpleNamespace(id=boss, role="ADMIN"))
    client.post(f"{LIST}/delete/{last}")
    assert _notices(client) == ["마지막 관리자는 삭제할 수 없습니다."]
    assert _user(last).is_active


def test_last_admin_keeps_the_admin_role(client, boss):
    client.post(f"{LIST}/edit/{boss}", data={**FORM, "username": "boss", "role": "MANAGER"})
    assert "마지막 관리자의 역할은 변경할 수 없습니다." in _notices(client)
    assert _user(boss).role == "ADMIN"


def test_deleting_keeps_the_row_and_hides_the_username(client, boss):
    worker = people.add_person("worker")
    client.post(f"{LIST}/delete/{worker}")
    user = _user(worker)
    assert user is not None and not user.is_active
    assert user.username == f"deleted_{worker}_worker" and user.name == "탈퇴 사용자"
    assert not check_password_hash(user.password, people.PASSWORD)
    [log] = _logs("USER_DEACTIVATE")
    assert (log.user_id, log.target_id, log.detail["username_before"]) == (boss, worker, "worker")


def test_only_rejecting_a_signup_removes_the_row(client, boss):
    waiting = people.add_waiting()
    client.post(f"{LIST}/reject/{waiting}")
    assert _user(waiting) is None
    assert db_session.query(SecurityLog).filter(SecurityLog.message.contains("가입 거절(삭제): newbie")).count() == 1


def test_signup_with_rows_that_cannot_be_detached_is_not_rejected(client, boss):
    waiting = people.add_waiting()
    people.add_order_assignment(waiting)
    client.post(f"{LIST}/reject/{waiting}")
    assert _notices(client) == ["이 사용자는 주문 배정, 주문 배정 실행 이력이(가) 남아 있어 삭제할 수 없습니다. 계정 비활성화를 사용하세요."]
    assert _user(waiting).approval_status == "PENDING"


# --- 고치기 -------------------------------------------------------------------


@pytest.mark.parametrize("role", ["ADMIN", "STAFF"])
def test_partner_accounts_are_not_edited_here(client, boss, role):
    partner = people.add_partner()
    response = client.post(f"{LIST}/edit/{partner}", data={**FORM, "role": role})
    assert response.location.endswith("/admin/partners")
    assert (_user(partner).role, _user(partner).name) == ("PARTNER", "partner_kim 가짜")


@pytest.mark.parametrize("password", ["short1", "onlyletters", "1234567890"])
def test_weak_passwords_are_refused(client, boss, password):
    worker = people.add_person("worker")
    client.post(f"{LIST}/edit/{worker}", data={**FORM, "new_password": password})
    client.post(f"{LIST}/add", data={**FORM, "username": "weak", "password": password})
    assert check_password_hash(_user(worker).password, people.PASSWORD) and _user(worker).name == "worker 가짜"
    assert db_session.query(User).filter_by(username="weak").count() == 0


def test_old_style_account_needs_a_new_password_to_turn_on(client, boss):
    worker = people.add_person("worker", is_legacy=True, is_active=False)
    client.post(f"{LIST}/edit/{worker}", data=FORM)
    assert not _user(worker).is_active
    client.post(f"{LIST}/edit/{worker}", data={**FORM, "new_password": "Zyxwvu98"})
    assert _user(worker).is_active and check_password_hash(_user(worker).password, "Zyxwvu98")


def test_role_or_team_change_ends_open_logins(client, boss):
    worker = people.add_person("worker")
    client.post(f"{LIST}/edit/{worker}", data=FORM)
    assert _user(worker).session_version == 0
    client.post(f"{LIST}/edit/{worker}", data={**FORM, "role": "MANAGER"})
    client.post(f"{LIST}/edit/{worker}", data={**FORM, "role": "MANAGER", "team": "CS"})
    assert _user(worker).session_version == 2


def test_edit_is_logged_without_the_password(client, boss):
    worker = people.add_person("worker")
    client.post(f"{LIST}/edit/{worker}", data={**FORM, "role": "MANAGER", "new_password": "Zyxwvu98"})
    [log], [reset] = _logs("USER_UPDATE"), _logs("USER_PASSWORD_RESET")
    assert log.detail == {"changes": {"role": {"from": "STAFF", "to": "MANAGER"}}}
    assert log.message == f"사용자 #{worker} 수정: role STAFF→MANAGER"
    assert (reset.user_id, reset.target_id, reset.message) == (boss, worker, f"사용자 #{worker} 비밀번호 재설정(관리자 #{boss})")
    everything = [(row.message, str(row.detail)) for row in db_session.query(SecurityLog)]
    assert not any("Zyxwvu98" in text or _user(worker).password in text for row in everything for text in row)


def test_approval_and_reset_are_logged(client, boss):
    waiting = people.add_waiting()
    request_id = people.add_reset_request(people.add_person("forgot"))
    client.post(f"{LIST}/approve/{waiting}", data={"role": "STAFF", "team": "SALES"})
    client.post(f"/admin/password-reset/{request_id}/handle", data={"action": "done"})
    [approved], [handled] = _logs("USER_APPROVE"), _logs("RESET_REQUEST_HANDLE")
    assert approved.detail["changes"] == {"role": {"from": "VIEWER", "to": "STAFF"}, "team": {"from": None, "to": "SALES"}}
    assert handled.detail == {"changes": {"status": {"from": "PENDING", "to": "DONE"}}}
    assert (approved.user_id, handled.user_id) == (boss, boss)
    assert db_session.get(PasswordResetRequest, request_id).handled_by_user_id == boss


def test_list_never_shows_a_password_hash(client, boss):
    worker = people.add_person("worker", is_legacy=True)
    secret = _user(worker).password
    for url in (LIST, f"{LIST}/edit/{worker}"):
        assert secret not in client.get(url).get_data(as_text=True)
