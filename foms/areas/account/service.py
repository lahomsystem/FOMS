"""로그인해도 되는지 가리고, 가입 신청을 받고, 내 이름과 비밀번호를 바꾼다."""

from __future__ import annotations

import logging
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, NamedTuple

from sqlalchemy.orm import Session, scoped_session

from foms.core.auth import TEAMS, check_password, get_user_by_id, get_user_by_username, log_access
from foms.core.db import get_db
from foms.services.auth.freelancer_edit_guards import freelancer_profile_name
from foms.services.error_logging import log_handled_exception
from foms.services.security.account_requests import (
    APPROVAL_ACTIVE,
    APPROVAL_PENDING,
    NOTIF_ACCOUNT_SIGNUP,
    notify_admins_account_event,
    submit_password_reset_request,
)
from foms.services.security.auth_rate.login_lockout import (
    LOCK_SCOPE_ACCOUNT,
    clear_login_failures,
    is_login_locked,
    login_account_lockout_threshold,
    login_lockout_seconds,
    login_lockout_threshold,
    register_login_failure,
)
from foms.services.security.password_policy import set_strong_password, validate_password_strength
from foms.services.security.session_guard import (
    SESSION_VERSION_KEY,
    bump_session_version,
    revoke_session,
    user_session_version,
)
from models import User

#: 저장에 실패하면 오류의 종류만 적는다.
logger = logging.getLogger(__name__)

__all__ = [
    "LoginCheck",
    "Notice",
    "Refusal",
    "ask_password_reset",
    "check_login",
    "end_sessions",
    "has_no_user",
    "join",
    "save_profile",
    "update_last_login",
]

Database = Session | scoped_session[Session]

_WRONG_LOGIN = "아이디 또는 비밀번호가 일치하지 않습니다."
_JOIN_FAILED = "가입 신청 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요."


class Notice(NamedTuple):
    """화면 위에 띄울 안내 한 줄."""

    text: str
    kind: str


class Refusal(Exception):
    """받은 값을 그대로 저장할 수 없다. 글은 화면에 그대로 보인다."""


@dataclass(frozen=True)
class LoginCheck:
    """아이디와 비밀번호를 확인한 결과.

    Attributes:
        user: 로그인해도 되는 사람. 막았으면 None 이다.
        notice: 막은 까닭.
        is_locked: 여러 번 틀려 잠겼으면 True 다.
    """

    user: User | None = None
    notice: Notice | None = None
    is_locked: bool = False


class _Failure(NamedTuple):
    """로그인에 실패한 까닭. 앞의 둘은 기록에, 끝의 것은 화면에 쓴다."""

    reason: str
    log_text: str
    screen_text: str


def check_login(username: str | None, password: str | None) -> LoginCheck:
    """로그인해도 되는지 가린다. 막을 때는 기록을 남긴다. 비밀번호는 기록에 적지 않는다."""
    if not username or not password:
        return LoginCheck(notice=Notice("아이디와 비밀번호를 모두 입력해주세요.", "error"))
    # 잠긴 동안에는 계정을 찾지도, 비밀번호를 맞춰 보지도 않는다.
    if is_login_locked(username):
        return _locked()
    user = get_user_by_username(username)
    failure = _find_failure(username, password, user)
    if failure:
        _log_failure(username, user, failure.reason, failure.log_text)
        if _note_login_failure(username, user.id if user else None):
            return _locked()
        return LoginCheck(notice=Notice(failure.screen_text, "error"))
    # 비밀번호가 맞았으니 승인을 기다리는 사람이어도 틀린 횟수는 지운다.
    clear_login_failures(username)
    # 승인 대기는 비밀번호가 맞은 사람에게만 알린다.
    if (user.approval_status or APPROVAL_ACTIVE) == APPROVAL_PENDING:
        _log_failure(username, user, "pending_approval", f"로그인 거부: 승인 대기 계정 {username} (ID: {user.id})")
        return LoginCheck(notice=Notice("가입 승인 대기 중입니다. 관리자 승인 후 로그인할 수 있습니다.", "warning"))
    return LoginCheck(user=user)


def _find_failure(username: str, password: str, user: User | None) -> _Failure | None:
    if not user:
        return _Failure("unknown_username", f"로그인 실패: 사용자 {username} (계정 없음)", _WRONG_LOGIN)
    if not user.is_active:
        log_text = f"로그인 실패: 비활성화된 계정 {username} (ID: {user.id})"
        # 승인 대기처럼, 쓰지 않는 계정이라는 것도 비밀번호가 맞은 사람에게만 알린다.
        is_owner = check_password(user, password)
        screen_text = "비활성화된 계정입니다. 관리자에게 문의하세요." if is_owner else _WRONG_LOGIN
        return _Failure("inactive_account", log_text, screen_text)
    if not check_password(user, password):
        log_text = f"로그인 실패: 사용자 {username} (ID: {user.id}) (비밀번호 오류)"
        return _Failure("bad_password", log_text, _WRONG_LOGIN)
    return None


def _log_failure(username: str, user: User | None, reason: str, log_text: str) -> None:
    log_access(log_text, user.id if user else None, action="LOGIN_FAIL", detail={"reason": reason, "username": username})


def _locked() -> LoginCheck:
    minutes = login_lockout_seconds() // 60
    text = f"로그인 시도가 너무 많아 잠시 잠겼습니다. {minutes}분 뒤 다시 시도해주세요."
    return LoginCheck(notice=Notice(text, "error"), is_locked=True)


def _note_login_failure(username: str, user_id: int | None) -> bool:
    """틀린 횟수를 하나 올린다. 이번에 새로 잠겼으면 기록을 남기고 True 를 준다.

    기록의 ``scope`` 가 ``account`` 이면 접속 위치를 바꿔 가며 한 아이디로 계속 틀린 것이다.
    """
    scope = register_login_failure(username)
    if scope is None:
        return False
    if scope == LOCK_SCOPE_ACCOUNT:
        threshold, where = login_account_lockout_threshold(), "계정 기준"
    else:
        threshold, where = login_lockout_threshold(), "같은 접속 위치"
    log_access(
        f"로그인 잠금: 사용자 {username} ({where} 연속 실패 {threshold}회)",
        user_id,
        action="LOGIN_LOCKED",
        detail={
            "reason": "lockout_threshold",
            "username": username,
            "scope": scope,
            "threshold": threshold,
            "lock_seconds": login_lockout_seconds(),
        },
    )
    return True


def update_last_login(user_id: int) -> None:
    """마지막으로 로그인한 때를 UTC 로 적는다. 적지 못해도 로그인은 그대로 된다."""
    db = get_db()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
            db.commit()
    except Exception:  # noqa: BLE001 — 시각을 못 적었다고 로그인을 막지 않는다.
        db.rollback()
        log_handled_exception("auth update_last_login")


def end_sessions(user_ids: set[int], session_id: str | None) -> None:
    """로그아웃한 세션을 다시 못 쓰게 한다. 저장은 뒤따르는 로그아웃 기록이 함께 한다.

    세션 표지가 없는 옛 세션은 하나만 골라 끊을 수 없어, 그 계정의 세션을 모두 끊는다.
    """
    for user_id in user_ids:
        user = get_user_by_id(user_id)
        if user is None:
            continue
        if session_id:
            revoke_session(user, session_id)
        else:
            bump_session_version(user)


def has_no_user(db: Database) -> bool:
    """아직 아무도 가입하지 않았는가. 그렇다면 처음 가입하는 사람이 관리자가 된다."""
    return db.query(User).count() == 0


def join(db: Database, form: Mapping[str, str], is_first: bool) -> Notice:
    """가입 신청을 받는다. 처음 가입하는 사람은 바로 관리자가 되고, 그다음부터는 관리자의 승인을 기다린다.

    Raises:
        Refusal: 받은 값이 틀렸거나 저장하지 못했다.
    """
    user = _new_user(form, is_first)
    username, name, team = user.username, user.name, user.team
    try:
        db.add(user)
        db.flush()
        user_id = user.id
        if is_first:
            db.commit()
            _log_first_admin(username, user_id)
            return Notice("관리자 계정이 성공적으로 등록되었습니다. 로그인해주세요.", "success")
        notify_admins_account_event(
            db,
            notification_type=NOTIF_ACCOUNT_SIGNUP,
            title="새 가입 신청",
            message=(
                f"{name}({username}) 님이 가입을 신청했습니다. "
                f"희망 팀: {TEAMS.get(team, '미지정')}. 사용자 관리에서 승인/거절하세요."
            ),
        )
        db.commit()
        log_access(f"가입 신청 접수: {username} (ID: {user_id})", user_id)
    except Exception as exc:
        db.rollback()
        log_handled_exception("auth register commit")
        raise Refusal(_JOIN_FAILED) from exc
    return Notice("가입 신청이 접수되었습니다. 관리자 승인 후 로그인할 수 있습니다.", "success")


def _new_user(form: Mapping[str, str], is_first: bool) -> User:
    """폼을 확인하고 아직 저장하지 않은 사용자를 만든다."""
    username, name = ((form.get(key) or "").strip() for key in ("username", "name"))
    password, team = form.get("password"), form.get("team") or None
    if not (username and password and form.get("confirm_password") and name):
        raise Refusal("모든 필수 필드를 입력해주세요.")
    if len(username) < 2 or len(username) > 64:
        raise Refusal("사용자 아이디는 2~64자여야 합니다.")
    if password != form.get("confirm_password"):
        raise Refusal("비밀번호가 일치하지 않습니다.")
    _refuse_weak_password(password)
    if team is not None and team not in TEAMS:
        raise Refusal("유효하지 않은 팀입니다.")
    if get_user_by_username(username):
        raise Refusal("이미 존재하는 아이디입니다.")
    user = User(
        username=username,
        name=name,
        role="ADMIN" if is_first else "VIEWER",
        team=None if is_first else team,
        is_active=True,
        approval_status=APPROVAL_ACTIVE if is_first else APPROVAL_PENDING,
    )
    set_strong_password(user, password)
    return user


def _refuse_weak_password(password: str) -> None:
    is_strong, reason = validate_password_strength(password)
    if not is_strong:
        raise Refusal(reason)


def _log_first_admin(username: str, user_id: int) -> None:
    """첫 관리자는 승인 없이 생기므로, 어디서 생겼는지 나중에 찾을 수 있게 따로 기록한다."""
    log_access(
        f"최초 관리자 부트스트랩 가입: {username} (ID: {user_id})",
        user_id,
        action="USER_BOOTSTRAP",
        target_type="user",
        target_id=user_id,
        detail={"username": username, "role": "ADMIN"},
    )


def ask_password_reset(db: Database, username: str, request_ip: str | None) -> None:
    """비밀번호 재설정 요청을 적어 둔다. 재설정은 관리자가 한다. 아이디가 없거나 저장하지 못해도 알리지 않는다."""
    try:
        _row, is_new = submit_password_reset_request(db, username, request_ip=request_ip)
        db.commit()
        if is_new:
            log_access(f"비밀번호 재설정 요청 접수: 입력 '{username}'")
    except Exception:  # noqa: BLE001 — 어떤 일이 있어도 화면에는 같은 답을 준다. 오류는 서버 기록에 남긴다.
        db.rollback()
        log_handled_exception("auth password_reset_request commit")


def save_profile(
    db: Database, user: User, form: Mapping[str, str], login_session: MutableMapping[str, Any]
) -> list[Notice]:
    """내 이름을 저장하고, 비밀번호 세 칸을 모두 적었으면 비밀번호도 바꾼다. 띄울 안내를 차례대로 준다.

    이름을 먼저 저장하므로, 비밀번호가 틀려도 이름은 바뀌어 있다.

    Raises:
        Refusal: 받은 값이 틀렸거나 저장하지 못했다.
    """
    name = freelancer_profile_name(user, form.get("name"))  # 프리랜서는 제 이름을 바꿀 수 없다.
    if not name:
        raise Refusal("이름을 입력해주세요.")
    notices = [Notice("프로필이 업데이트되었습니다.", "success")]
    try:
        user.name = name
        db.commit()
        if all(form.get(key) for key in ("current_password", "new_password", "confirm_password")):
            _change_password(db, user, form, login_session)
            notices.insert(0, Notice("비밀번호가 성공적으로 변경되었습니다.", "success"))
    except Refusal:
        raise
    except Exception as exc:
        db.rollback()
        logger.warning("내 정보 저장 실패: %s", type(exc).__name__)
        raise Refusal("내 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.") from exc
    return notices


def _change_password(
    db: Database, user: User, form: Mapping[str, str], login_session: MutableMapping[str, Any]
) -> None:
    """비밀번호를 바꾼다. 다른 기기는 모두 로그아웃되고 지금 쓰는 기기만 남는다."""
    if not check_password(user, form["current_password"]):
        raise Refusal("현재 비밀번호가 일치하지 않습니다.")
    if form["new_password"] != form["confirm_password"]:
        raise Refusal("새 비밀번호가 일치하지 않습니다.")
    _refuse_weak_password(form["new_password"])
    set_strong_password(user, form["new_password"])
    db.commit()
    login_session[SESSION_VERSION_KEY] = user_session_version(user)
    log_access("비밀번호 변경 완료", user.id)
