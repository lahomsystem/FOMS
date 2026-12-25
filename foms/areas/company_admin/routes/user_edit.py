"""사용자 수정 화면의 주소."""

from __future__ import annotations

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from foms.areas.company_admin.queries.users import count_admins, find_user
from foms.areas.company_admin.routes.notices import show_notices
from foms.areas.company_admin.service.user_pages import edit_page
from foms.areas.company_admin.service.user_save import edit_user as save_user
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import role_required
from models import User

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def edit_user(user_id: int) -> str | Response:
    """사용자 수정 화면을 보이고, 폼을 받으면 저장한다."""
    db = get_db()
    user = find_user(db, user_id)
    if not user:
        flash("사용자를 찾을 수 없습니다.", "error")
        return redirect(url_for("auth.user_list"))
    # 협력사 계정은 소속 협력사 칸이 역할과 짝을 이룬다. 여기서 고치면 둘이 어긋난다.
    if user.partner_org_id is not None:
        flash("협력사 계정은 협력사 관리 화면에서 고칩니다.", "info")
        return redirect(url_for("admin.partners"))
    if request.method != "POST":
        return render_template("company_admin/user_edit.html", **edit_page(db, user))
    if user.role == "ADMIN" and request.form.get("role") != "ADMIN" and count_admins(db) == 1:
        flash("마지막 관리자의 역할은 변경할 수 없습니다.", "error")
        return redirect(url_for("auth.edit_user", user_id=user_id))
    return _save(user_id, user)


def _save(user_id: int, user: User) -> str | Response:
    db = get_db()
    admin_id = session.get("user_id")
    outcome = save_user(db, user, request.form, admin_id)
    if outcome.username and user_id == admin_id:
        session["username"] = outcome.username
    show_notices(outcome)
    if outcome.is_saved:
        return redirect(url_for("auth.user_list"))
    return render_template("company_admin/user_edit.html", **edit_page(db, user, outcome))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"auth.edit_user": edit_user}
