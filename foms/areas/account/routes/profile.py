"""내 정보 화면의 주소."""

from __future__ import annotations

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from foms.areas.account import service
from foms.core.auth import login_required
from foms.core.db import get_db
from models import User

__all__ = ["profile"]


@login_required
def profile() -> str | Response:
    """내 이름과 비밀번호를 보고 바꾼다."""
    db = get_db()
    user = db.query(User).filter(User.id == session.get("user_id")).first()
    if not user:
        session.clear()
        flash("사용자를 찾을 수 없습니다. 다시 로그인해주세요.", "error")
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        try:
            for notice in service.save_profile(db, user, request.form, session):
                flash(*notice)
            return redirect(url_for("auth.profile"))
        except service.Refusal as refusal:
            flash(str(refusal), "error")
    return render_template("account/profile.html", user=user)
