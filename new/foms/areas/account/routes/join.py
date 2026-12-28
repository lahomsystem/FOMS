"""가입 신청과 비밀번호 재설정 요청의 주소."""

from __future__ import annotations

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from foms.areas.account import service
from foms.core.auth import TEAMS
from foms.core.db import get_db
from foms.services.post_auth_navigation import authenticated_home_url

__all__ = ["password_reset_request", "register"]


def register() -> str | Response:
    """가입 신청 화면을 보이고, 신청을 받으면 로그인 화면으로 보낸다."""
    if "user_id" in session:
        return redirect(authenticated_home_url(user_id=session.get("user_id"), request=request))
    db = get_db()
    is_first = service.has_no_user(db)
    if request.method == "POST":
        try:
            flash(*service.join(db, request.form, is_first))
            return redirect(url_for("auth.login"))
        except service.Refusal as refusal:
            flash(str(refusal), "error")
    return render_template("account/register.html", teams=TEAMS, is_bootstrap=is_first)


def password_reset_request() -> str | Response:
    """비밀번호 재설정 요청 화면을 보이고, 요청을 받으면 로그인 화면으로 보낸다."""
    if "user_id" in session:
        return redirect(url_for("auth.profile"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        if username:
            service.ask_password_reset(get_db(), username, request.remote_addr)
            flash("재설정 요청이 접수되었습니다. 관리자가 확인 후 처리합니다.", "success")
            return redirect(url_for("auth.login"))
        flash("아이디를 입력해주세요.", "error")
    return render_template("account/password_reset_request.html")
