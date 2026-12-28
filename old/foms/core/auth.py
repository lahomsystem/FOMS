"""지금 로그인한 사람, 사용자 찾기, 로그인과 역할로 막기, 비밀번호 확인, 기록 남기기."""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import flash, g, has_request_context, redirect, request, session, url_for
from werkzeug.security import check_password_hash

from foms.core.access import ROLES, TEAMS, get_request_user, get_user_by_id, get_user_by_username, role_required
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.security_log_writer import record_security_log as log_access
from models import User

__all__ = [
    "ACCOUNTING_TEAM",
    "OPERATOR_ROLES",
    "ROLES",
    "TEAMS",
    "check_password",
    "current_user",
    "event_actor_and_source",
    "get_request_user",
    "get_user_by_id",
    "get_user_by_username",
    "is_accounting_or_admin",
    "is_platform_operator",
    "log_access",
    "login_required",
    "operator_required",
    "role_required",
    "signed_in_value",
    "user_team",
]

#: 날짜 · 입금 맞추기가 옛 코드와 같은 이름으로 기록해야 로그에서 함께 찾아진다.
logger = logging.getLogger("foms.services.order_date_sync")

#: 회계팀의 팀 코드.
ACCOUNTING_TEAM = "ACCOUNTING"

#: 백업 · 서버 상태처럼 프로그램 자체를 돌보는 화면을 볼 수 있는 역할.
OPERATOR_ROLES = ("ADMIN",)

#: 팀으로 자격을 따지는 역할. ADMIN 은 팀과 상관없이 되고, 나머지 역할은 팀과 상관없이 안 된다.
_TEAM_CAPABLE_ROLES = ("MANAGER", "STAFF")


def current_user() -> User | None:
    """지금 로그인한 사람. 로그인하지 않았으면 None 이다."""
    return getattr(g, "current_user", None)


def signed_in_value() -> Any:
    """로그인할 때 세션에 적어 둔 사용자 번호를 적힌 그대로 준다. 요청 밖이거나 로그인하지 않았으면 None 이다.

    DB 를 읽지 않으니 저장하는 도중에도 부를 수 있다. 숫자인지는 부르는 쪽이 본다.
    """
    return session.get("user_id") if has_request_context() else None


def event_actor_and_source(log_prefix: str = "[DateSync]", log: logging.Logger | None = None) -> tuple[int | None, str]:
    """주문 이력에 남길 사람 번호와 들어온 길(Flask 주소 이름)을 돌려준다.

    저장하는 도중에 불리므로 예외를 내지 않는다. 요청 밖(워커 · 스크립트)에서는 (None, "system") 이다.

    Args:
        log_prefix: 실패를 기록할 때 붙일 머리말.
        log: 기록할 로거. 없으면 이 문의 로거다.
    """
    try:
        if not has_request_context():
            return None, "system"
        raw_user_id = session.get("user_id")
        actor = int(raw_user_id) if str(raw_user_id or "").strip().isdigit() else None
        source = str(request.endpoint or request.path or "request")[:80]
        return actor, source
    except (RuntimeError, ValueError, TypeError) as exc:
        (log or logger).debug("%s actor resolve skipped outside request: %s", log_prefix, exc)
        return None, "system"


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """로그인하지 않은 사람을 로그인 화면으로 보낸다. 로그인하면 보던 주소로 돌아온다."""

    @wraps(view)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        if not session.get("user_id"):
            return _to_login("로그인이 필요합니다.")
        user = current_user()
        if not user or not user.is_active:
            session.clear()
            return _to_login("로그인 세션이 유효하지 않습니다. 다시 로그인해주세요.")
        return view(*args, **kwargs)

    return guarded


def _to_login(message: str) -> Any:
    flash(message, "error")
    path = request.path or url_for("order_pages.index")
    query = request.query_string.decode("utf-8", errors="ignore")
    return redirect(url_for("auth.login", next=f"{path}?{query}" if query else path))


def user_team(user: Any) -> str:
    """사용자의 팀 코드를 돌려준다. 앞뒤 빈칸을 떼고 대문자로 맞추며, 팀이 없으면 빈 글이다.

    옛 팀 코드 MEASURE(실측팀)는 영업팀(SALES)으로 돌려준다.
    """
    return normalize_team(getattr(user, "team", None))


def is_platform_operator(user: Any) -> bool:
    """서버 상태나 백업처럼 프로그램 자체를 돌보는 화면을 볼 수 있는 사람인지 판정한다.

    지금은 관리자와 같다. 여러 회사가 쓰게 되면 회사 관리자와 프로그램 운영자를 여기서 가른다.
    """
    return getattr(user, "role", None) in OPERATOR_ROLES


def operator_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """:func:`is_platform_operator` 인 사람만 들여보낸다. 막힌 사람에게 하는 일은 ``role_required`` 와 같다."""
    return role_required(OPERATOR_ROLES)(view)


def check_password(user: User, raw: str) -> bool:
    """입력한 비밀번호가 그 사람의 것인지 확인한다."""
    return check_password_hash(user.password, raw)


def is_accounting_or_admin(user: Any) -> bool:
    """정산 화면을 볼 수 있는 사람인지 판정한다.

    ADMIN 이거나, 회계팀의 MANAGER · STAFF 여야 한다. 비활성 계정은 볼 수 없다.
    권한 엔진은 MANAGER 를 팀과 상관없이 통과시키므로 이 판정을 따로 거쳐야 한다.
    """
    if user is None or not getattr(user, "is_active", True):
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    if role not in _TEAM_CAPABLE_ROLES:
        return False
    return user_team(user) == ACCOUNTING_TEAM
