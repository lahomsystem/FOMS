"""foms/core 가 내주는 사람과 권한의 문이 정해 둔 답을 내는지 확인한다."""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

import pytest
from flask import g, get_flashed_messages, session
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

import db as old_db
from foms.core import access, auth
from foms.services import security_log_writer, settlement_channel_access
from foms.web import auth as web_auth
from foms.web.auth import routes as auth_routes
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


SIGN_IN = [("error", "로그인이 필요합니다.")]
SIGN_IN_AGAIN = [("error", "로그인 세션이 유효하지 않습니다. 다시 로그인해주세요.")]


@pytest.mark.parametrize(
    ("path", "login"),
    [
        ("/", "/login?next=/"),
        (
            "/settlement?month=2026-04&q=%ED%95%9C%EA%B8%80",
            "/login?next=/settlement?month%3D2026-04%26q%3D%25ED%2595%259C%25EA%25B8%2580",
        ),
        ("/a?x=%FF", "/login?next=/a?x%3D%25FF"),
    ],
)
@pytest.mark.parametrize(
    ("user_id", "user", "notice"),
    [
        (None, None, SIGN_IN),
        (1, None, SIGN_IN_AGAIN),
        (1, _person(is_active=False), SIGN_IN_AGAIN),
        (1, _person(), None),
    ],
)
def test_login_required_lets_only_signed_in_people_through(app, path, login, user_id, user, notice):
    answer = _visit(app, auth.login_required, path, user_id, user)

    assert answer == ((302, login, notice, {}) if notice else ("화면 7", None, [], {"user_id": 1}))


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
    assert auth_routes.login_required is web_auth.login_required is auth.login_required


@pytest.mark.parametrize(
    "name",
    [
        "ROLES",
        "TEAMS",
        "get_request_user",
        "get_user_by_id",
        "get_user_by_username",
        "log_access",
        "role_required",
    ],
)
def test_the_login_screens_hand_out_the_same_doors(name):
    door = getattr(access, name)

    assert getattr(auth_routes, name) is door
    assert getattr(web_auth, name) is door
    assert getattr(auth, name) is door


def test_names_of_roles_and_teams():
    assert access.ROLES == {"ADMIN": "관리자", "MANAGER": "매니저", "STAFF": "직원", "VIEWER": "뷰어"}
    assert access.TEAMS == {
        "CS": "CS(라홈팀/하우드팀)",
        "SALES": "영업팀",
        "DRAWING": "도면팀",
        "PRODUCTION": "생산팀",
        "CONSTRUCTION": "시공팀",
        "SHIPMENT": "출고팀",
        "ACCOUNTING": "회계팀",
    }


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
    ("args", "more", "row"),
    [
        (("글만",), {}, (None, "글만", None, None, None, None)),
        (("사람과 덧붙임", 1, {"주문": 3}), {}, (1, "사람과 덧붙임", None, None, None, {"주문": 3})),
        (
            ("덧붙임이 dict 가 아님", 1, "글자"),
            {"detail": {"칸": "값"}},
            (1, "덧붙임이 dict 가 아님", None, None, None, {"additional_data": "글자", "칸": "값"}),
        ),
        (
            ("겹치는 칸", 1, {"칸": "앞"}, True),
            {"detail": {"칸": "뒤"}, "action": "USER_UPDATE"},
            (1, "겹치는 칸", "USER_UPDATE", None, None, {"칸": "뒤"}),
        ),
        (
            ("대상", None),
            {"action": "LOGIN_FAIL", "target_type": "user", "target_id": 7},
            (None, "대상", "LOGIN_FAIL", "user", 7, None),
        ),
    ],
)
def test_log_access_leaves_one_row(app, args, more, row):
    with app.test_request_context("/settlement"):
        assert _new_logs(lambda: auth.log_access(*args, **more)) == [row]


def test_log_access_leaves_the_commit_to_the_caller_when_asked(app):
    db = old_db.db_session
    db.add(SecurityLog(message="먼저 쓴 글"))
    db.flush()  # SQLite 는 먼저 쓴 것이 있어야 안쪽 저장까지 함께 되돌린다.
    with app.test_request_context("/"):
        rows = _new_logs(lambda: (auth.log_access("되돌릴 글", None, None, False, db=db), db.rollback()))

    assert rows == []


#: 관리자만 들이는 두 가지 방법.
ADMIN_ONLY = pytest.mark.parametrize("guard", [auth.role_required(["ADMIN"]), auth.operator_required], ids=["role", "operator"])


@ADMIN_ONLY
@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "VIEWER", None])
def test_admin_only_screens_turn_everyone_else_away(app, guard, role):
    user = _user(role=role) if role else None
    user_id = user.id if user else 987_654
    seen = []
    logs = _new_logs(lambda: seen.append(_visit(app, guard, "/admin/x?a=1", user_id, user)))

    if role == "ADMIN":
        assert seen == [("화면 7", None, [], {"user_id": user_id})]
        assert logs == []
    elif role is None:
        gone = [("error", "사용자를 찾을 수 없습니다. 다시 로그인해주세요.")]
        assert seen == [(302, "/login", gone, {})]
        assert logs == []
    else:
        not_allowed = [("error", "이 페이지에 접근할 권한이 없습니다.")]
        assert seen == [(302, "/", not_allowed, {"user_id": user_id})]
        assert logs == [(user_id, "권한 없는 접근 시도: /admin/x", None, None, None, None)]


@ADMIN_ONLY
def test_admin_only_screens_send_strangers_to_login(app, guard):
    assert _visit(app, guard, "/admin/x?a=1", None, None) == (
        302,
        "/login?next=http://localhost/admin/x?a%3D1",
        SIGN_IN,
        {},
    )


def test_people_are_found_by_number_and_by_login_name(app):
    user = _user()
    with app.test_request_context("/"):
        assert auth.get_user_by_id(user.id) is user
        assert auth.get_user_by_username("core_base_user") is user
        assert auth.get_user_by_username("없는 사람") is None
        g.current_user = user
        with mock.patch.object(Session, "query", side_effect=AssertionError("다시 읽었다")):
            assert auth.get_request_user(str(user.id)) is user
        assert auth.get_request_user(987_654) is None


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
