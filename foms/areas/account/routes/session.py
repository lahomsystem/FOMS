"""로그인 · 로그아웃 · 다른 사람으로 보기의 주소."""

from __future__ import annotations

from urllib.parse import urlsplit

from flask import abort, flash, redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from foms.areas.account import service
from foms.core.auth import current_user, get_user_by_id, log_access, login_required
from foms.services.error_logging import log_handled_exception
from foms.services.post_auth_navigation import (
    authenticated_home_url,
    is_production_home_user,
    normalize_internal_next_url,
    production_home_url,
    resolve_post_login_redirect,
)
from foms.services.security.auth_rate.login_lockout import login_lockout_seconds
from foms.services.security.session_guard import (
    IMPERSONATOR_VERSION_KEY,
    SESSION_ID_KEY,
    SESSION_VERSION_KEY,
    pin_session,
    user_session_version,
)
from models import User

__all__ = ["login", "logout", "switch_back", "switch_user"]

Page = str | Response | tuple[str, int, dict[str, str]]


def login() -> Page:
    """로그인 화면을 보이고, 로그인하면 보던 화면이나 그 사람의 첫 화면으로 보낸다."""
    signed_in_id = session.get("user_id")
    if signed_in_id:
        if _is_active_user(signed_in_id):
            return redirect(authenticated_home_url(user_id=signed_in_id, request=request))
        session.clear()
        flash("기존 로그인 세션이 만료되어 다시 로그인해주세요.", "warning")
    next_url = _normalize_next_url(request.values.get("next"))
    if request.method == "POST":
        check = service.check_login(request.form.get("username"), request.form.get("password"))
        if check.user:
            return _sign_in(check.user)
        flash(*check.notice)
        if check.is_locked:
            return _login_locked_response(next_url)
    return render_template("account/login.html", next_url=next_url)


def _is_active_user(user_id: int) -> bool:
    try:
        user = get_user_by_id(user_id)
    except Exception:  # noqa: BLE001 — 누구인지 읽지 못하면 다시 로그인하게 한다.
        log_handled_exception("auth login signed-in user")
        return False
    return bool(user and user.is_active)


def _normalize_next_url(raw_next: str | None) -> str:
    """로그인한 뒤 갈 주소. 우리 화면의 주소가 아니면 첫 화면으로 바꾼다."""
    return normalize_internal_next_url(raw_next, fallback=url_for("order_pages.index"))


def _login_locked_response(next_url: str) -> Page:
    """잠겼다고 답한다. 무엇 때문에 잠겼는지, 그 계정이 있는지는 알리지 않는다."""
    headers = {"Retry-After": str(login_lockout_seconds())}
    return render_template("account/login.html", next_url=next_url), 429, headers


def _sign_in(user: User) -> Response:
    _become(user)
    pin_session(session, user)
    session.permanent = True
    service.update_last_login(user.id)
    log_access(
        f"로그인 성공: 사용자 {user.username} (ID: {user.id})",
        user.id,
        action="LOGIN_OK",
        detail={"username": user.username},
    )
    flash(f"{user.name}님, 환영합니다!", "success")
    return redirect(resolve_post_login_redirect(request.values.get("next"), user_id=user.id, request=request))


def _become(user: User) -> None:
    """지금부터 이 사람으로 본다."""
    session["user_id"] = user.id
    session["username"] = user.username
    session["role"] = user.role


def logout() -> Response:
    """로그아웃하고 로그인 화면으로 보낸다. 복사해 둔 같은 쿠키도 못 쓰게 한다."""
    if "user_id" in session:
        user_id = session["user_id"]
        username = session.get("username", "Unknown")
        service.end_sessions({user_id, session.get("impersonating_from")} - {None}, session.get(SESSION_ID_KEY))
        session.clear()
        log_access(f"로그아웃: 사용자 {username} (ID: {user_id})", user_id)
        flash("로그아웃되었습니다.", "success")
    return redirect(url_for("auth.login"))


@login_required
def switch_user(target_user_id: int) -> Response:
    """관리자가 다른 사람의 화면을 그 사람으로 들어가 본다. 관리자가 아니면 403 이다."""
    actor = current_user()
    if actor.role != "ADMIN":
        log_access(f"switch-user 권한 없는 시도 (요청자 ID:{actor.id}, 대상 ID:{target_user_id})", actor.id)
        abort(403)
    target = get_user_by_id(target_user_id)
    refusal = _why_not_switch(target, actor.id)
    if refusal:
        flash(*refusal)
        return redirect(request.referrer or url_for("order_pages.index"))
    if target.id == session.get("impersonating_from"):
        return switch_back()
    _switch_to(target, actor)
    return redirect(_first_page_of(target))


def _why_not_switch(target: User | None, admin_id: int) -> service.Notice | None:
    if not target:
        return service.Notice("대상 사용자를 찾을 수 없습니다.", "error")
    if not target.is_active:
        return service.Notice("비활성화된 사용자로 전환할 수 없습니다.", "error")
    if target.id == admin_id:
        return service.Notice("이미 본인 계정입니다.", "info")
    return None


def _switch_to(target: User, admin: User) -> None:
    """돌아올 관리자를 세션에 적어 두고 대상으로 바꾼다.

    다른 관리자로 들어가 있는 동안 또 바꿔도, 돌아올 사람과 기록에 남는 사람은 처음 관리자다.
    """
    if not session.get("impersonating_from"):
        session["impersonating_from"] = admin.id
        session[IMPERSONATOR_VERSION_KEY] = user_session_version(admin)
    admin_id = session["impersonating_from"]
    _become(target)
    session[SESSION_VERSION_KEY] = user_session_version(target)
    log_access(
        f"관리자(ID:{admin_id})가 사용자로 전환: {target.username} (ID:{target.id})",
        admin_id,
        action="IMPERSONATE",
        target_type="user",
        target_id=target.id,
        detail={"target_username": target.username},
    )
    flash(f"{target.name}({target.username})님으로 전환되었습니다.", "success")


def _first_page_of(target: User) -> str:
    """전환한 뒤 보일 화면. 시공팀과 생산팀은 보던 화면을 열 수 없을 때가 많아 저마다의 첫 화면으로 보낸다."""
    if target.team == "CONSTRUCTION":
        return url_for("erp_shipment_page.erp_shipment_dashboard")
    if is_production_home_user(target):
        return production_home_url()
    return request.referrer or authenticated_home_url(user_id=target.id, request=request)


@login_required
def switch_back() -> Response:
    """다른 사람으로 보던 관리자가 제 계정으로 돌아온다."""
    admin_id = session.get("impersonating_from")
    if not admin_id:
        flash("전환된 상태가 아닙니다.", "info")
        return redirect(url_for("order_pages.index"))
    admin = get_user_by_id(admin_id)
    session.pop("impersonating_from", None)
    if not admin:
        flash("원래 관리자 정보를 찾을 수 없습니다. 로그인해 주세요.", "error")
        return redirect(url_for("auth.logout"))
    seen_id = session.get("user_id")
    session[SESSION_VERSION_KEY] = session.pop(IMPERSONATOR_VERSION_KEY, user_session_version(admin))
    _become(admin)
    log_access(f"관리자 복귀: {admin.username} (ID:{admin.id}) — 전환 계정 ID:{seen_id}에서 복귀", admin.id)
    flash(f"관리자({admin.name}) 계정으로 복귀했습니다.", "success")
    # 협력사 화면은 관리자가 열 수 없어 협력사 관리로 보낸다.
    if urlsplit(request.referrer or "").path.startswith("/partner"):
        return redirect(url_for("admin.partners"))
    return redirect(request.referrer or url_for("order_pages.index"))
