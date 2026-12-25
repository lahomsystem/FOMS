"""foms/core 가 내주는 사람과 권한의 문이 옛 함수와 같은 답을 내는지 확인한다."""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

import pytest
from flask import g, get_flashed_messages, session
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

import db as old_db
from foms.core import auth
from foms.services import security_log_writer, settlement_channel_access
from foms.web.auth import routes as old_auth
from models import SecurityLog, User


def _person(role="STAFF", team=None, is_active=True) -> SimpleNamespace:
    return SimpleNamespace(role=role, team=team, is_active=is_active)


def _visit(app, guard, path, user_id, user):
    """`guard` 를 씌운 화면을 열어 보고 (답, 갈 주소, 알림 글, 남은 세션)을 돌려준다."""
    with app.test_request_context(path):
        if user_id is not None:
            session["user_id"] = user_id
        g.current_user = user
        answer = guard(lambda number: f"화면 {number}")(7)
        place = getattr(answer, "location", None)
        body = answer if place is None else answer.status_code
        return body, place, get_flashed_messages(with_categories=True), dict(session)


@pytest.mark.parametrize(
    "path", ["/", "/settlement?month=2026-04&q=%ED%95%9C%EA%B8%80", "/a?x=%FF"]
)
@pytest.mark.parametrize(
    ("user_id", "user", "gets_in"),
    [
        (None, None, False),
        (1, None, False),
        (1, _person(is_active=False), False),
        (1, _person(), True),
    ],
)
def test_login_required_does_what_the_old_one_does(app, path, user_id, user, gets_in):
    new = _visit(app, auth.login_required, path, user_id, user)

    assert new == _visit(app, old_auth.login_required, path, user_id, user)
    assert (new[0] == "화면 7") is gets_in


def test_login_required_drops_broken_letters_from_the_address(app):
    with app.test_request_context(environ_overrides={"QUERY_STRING": "q=가".encode()[:-1].decode("latin-1")}):
        answer = auth.login_required(lambda: "화면")()

    assert answer.location.endswith("next=/?q%3D")


def test_login_required_keeps_the_view_name():
    def settlement_page():
        """정산 화면."""

    assert auth.login_required(settlement_page).__name__ == "settlement_page"


def test_current_user_is_the_person_the_request_loaded(app):
    person = _person()
    with app.test_request_context("/"):
        assert auth.current_user() is None
        g.current_user = person
        assert auth.current_user() is person


@pytest.mark.parametrize(
    ("user", "allowed"),
    [
        (None, False),
        (_person("ADMIN"), True),
        (_person(" admin ", "CS"), True),
        (_person("ADMIN", is_active=False), False),
        (_person("STAFF", "ACCOUNTING"), True),
        (_person("MANAGER", "accounting"), True),
        (_person("MANAGER", "CS"), False),
        (_person("STAFF"), False),
        (_person("VIEWER", "ACCOUNTING"), False),
        (_person("SALES", "ACCOUNTING"), False),
        (_person("DRAWING", "ACCOUNTING"), False),
        (_person(None, "ACCOUNTING"), False),
        (SimpleNamespace(role="STAFF", team="ACCOUNTING"), True),
    ],
)
def test_who_may_see_settlement(user, allowed):
    assert auth.is_accounting_or_admin(user) is allowed


def test_old_names_still_point_here():
    assert settlement_channel_access.is_accounting_or_admin is auth.is_accounting_or_admin
    assert settlement_channel_access.ACCOUNTING_TEAM == auth.ACCOUNTING_TEAM == "ACCOUNTING"
    assert auth.log_access is security_log_writer.record_security_log


def _user(name="core_base_user", role="STAFF", **more) -> User:
    user = User(username=name, password=generate_password_hash("비밀 글자"), name="시험직원", role=role, **more)
    old_db.db_session.add(user)
    old_db.db_session.commit()
    return user


def _new_logs(act) -> list[tuple]:
    """`act` 를 하는 동안 새로 남은 보안 기록을 번호와 시각만 빼고 모두 돌려준다."""
    db = old_db.db_session
    before = {row.id for row in db.query(SecurityLog)}
    act()
    columns = [column.key for column in SecurityLog.__table__.columns if column.key not in ("id", "timestamp")]
    rows = db.query(SecurityLog).order_by(SecurityLog.id)
    return [tuple(getattr(row, key) for key in columns) for row in rows if row.id not in before]


@pytest.mark.parametrize(
    ("args", "more"),
    [
        (("글만",), {}),
        (("사람과 덧붙임", 1, {"주문": 3}), {}),
        (("덧붙임이 dict 가 아님", 1, "글자"), {"detail": {"칸": "값"}}),
        (("겹치는 칸", 1, {"칸": "앞"}, True), {"detail": {"칸": "뒤"}, "action": "USER_UPDATE"}),
        (("대상", None), {"action": "LOGIN_FAIL", "target_type": "user", "target_id": 7}),
    ],
)
def test_log_access_leaves_the_same_row_as_the_old_one(app, args, more):
    with app.test_request_context("/settlement"):
        new = _new_logs(lambda: auth.log_access(*args, **more))
        old = _new_logs(lambda: old_auth.log_access(*args, **more))

    assert len(new) == 1
    assert new == old


@pytest.mark.parametrize("log_access", [auth.log_access, old_auth.log_access])
def test_log_access_leaves_the_commit_to_the_caller_when_asked(app, log_access):
    db = old_db.db_session
    db.add(SecurityLog(message="먼저 쓴 글"))
    db.flush()  # SQLite 는 먼저 쓴 것이 있어야 안쪽 저장까지 함께 되돌린다.
    with app.test_request_context("/"):
        rows = _new_logs(lambda: (log_access("되돌릴 글", None, None, False, db=db), db.rollback()))

    assert rows == []


#: 옛 ``role_required(["ADMIN"])`` 을 갈음하는 둘.
ADMIN_ONLY = pytest.mark.parametrize("guard", [auth.role_required(["ADMIN"]), auth.operator_required], ids=["role", "operator"])


@ADMIN_ONLY
@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "VIEWER", None])
def test_admin_only_screens_do_what_the_old_ones_do(app, guard, role):
    user = _user(role=role) if role else None
    user_id = user.id if user else 987_654
    seen = {}
    for name, door in (("old", old_auth.role_required(["ADMIN"])), ("new", guard)):
        logs = _new_logs(lambda door=door, name=name: seen.update({
            name: _visit(app, door, "/admin/x?a=1", user_id, user),
        }))
        seen[name] = (seen[name], logs)

    assert seen["new"] == seen["old"]
    assert (seen["new"][0][0] == "화면 7") is (role == "ADMIN")
    assert len(seen["new"][1]) == (1 if role in ("STAFF", "VIEWER") else 0)


@ADMIN_ONLY
def test_admin_only_screens_send_strangers_to_login_like_the_old_ones(app, guard):
    new = _visit(app, guard, "/admin/x?a=1", None, None)

    assert new == _visit(app, old_auth.role_required(["ADMIN"]), "/admin/x?a=1", None, None)
    assert "/login" in new[1]


def test_people_are_found_like_the_old_way(app):
    user = _user()
    with app.test_request_context("/"):
        for module in (auth, old_auth):
            assert module.get_user_by_id(user.id) is user
            assert module.get_user_by_username("core_base_user") is user
            assert module.get_user_by_username("없는 사람") is None
            g.current_user = user
            with mock.patch.object(Session, "query", side_effect=AssertionError("다시 읽었다")):
                assert module.get_request_user(str(user.id)) is user
            assert module.get_request_user(987_654) is None
    assert (auth.ROLES, auth.TEAMS) == (old_auth.ROLES, old_auth.TEAMS)


def test_password_is_checked_against_the_saved_one(app):
    user = _user()

    assert auth.check_password(user, "비밀 글자") is True
    assert auth.check_password(user, "비밀 글자 ") is False


@pytest.mark.parametrize(
    ("user", "operator", "team"),
    [
        (None, False, ""),
        (_person("ADMIN"), True, ""),
        (_person("MANAGER", " construction "), False, "CONSTRUCTION"),
        (_person("STAFF", "MEASURE"), False, "SALES"),
    ],
)
def test_who_runs_the_program_and_which_team(user, operator, team):
    assert auth.is_platform_operator(user) is operator
    assert auth.user_team(user) == team
