"""지금 로그인한 사람, 로그인 요구, 정산을 볼 수 있는 사람, 기록 남기기."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import flash, g, redirect, request, session, url_for

from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.security_log_writer import record_security_log as log_access
from models import User

__all__ = [
    "ACCOUNTING_TEAM",
    "current_user",
    "is_accounting_or_admin",
    "log_access",
    "login_required",
]

#: 회계팀의 팀 코드.
ACCOUNTING_TEAM = "ACCOUNTING"

#: 팀으로 자격을 따지는 역할. ADMIN 은 팀과 상관없이 되고, 나머지 역할은 팀과 상관없이 안 된다.
_TEAM_CAPABLE_ROLES = ("MANAGER", "STAFF")


def current_user() -> User | None:
    """지금 로그인한 사람. 로그인하지 않았으면 None 이다."""
    return getattr(g, "current_user", None)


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
    return normalize_team(getattr(user, "team", None)) == ACCOUNTING_TEAM
