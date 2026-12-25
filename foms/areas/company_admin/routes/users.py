"""사용자 목록 · 추가 · 삭제와 가입 신청 · 비밀번호 재설정 요청의 주소."""

from __future__ import annotations

from flask import redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from foms.areas.company_admin.routes.notices import show_notices
from foms.areas.company_admin.service import user_requests
from foms.areas.company_admin.service.outcome import Outcome
from foms.areas.company_admin.service.user_pages import add_page, list_page
from foms.areas.company_admin.service.user_save import add_user as save_new_user
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import role_required

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def user_list() -> str:
    """사용자 목록."""
    page = list_page(get_db(), request.args.get("policy"))
    return render_template("company_admin/users.html", **page)


@login_required
@role_required(["ADMIN"])
def add_user() -> str | Response:
    """사용자 추가 화면을 보이고, 폼을 받으면 계정을 만든다."""
    if request.method == "POST":
        outcome = save_new_user(get_db(), request.form, session.get("user_id"))
        show_notices(outcome)
        if outcome.is_saved:
            return redirect(url_for("auth.user_list"))
    return render_template("company_admin/user_add.html", **add_page())


@login_required
@role_required(["ADMIN"])
def delete_user(user_id: int) -> Response:
    """계정을 끈다. 줄은 지우지 않는다."""
    return _back_to_list(user_requests.deactivate_user(get_db(), user_id, session.get("user_id")))


@login_required
@role_required(["ADMIN"])
def approve_user(user_id: int) -> Response:
    """가입 신청을 승인한다."""
    return _back_to_list(
        user_requests.approve_signup(get_db(), user_id, request.form, session.get("user_id"))
    )


@login_required
@role_required(["ADMIN"])
def reject_user(user_id: int) -> Response:
    """가입 신청을 거절한다."""
    return _back_to_list(user_requests.reject_signup(get_db(), user_id, session.get("user_id")))


@login_required
@role_required(["ADMIN"])
def handle_reset_request(request_id: int) -> Response:
    """비밀번호 재설정 요청을 처리함 또는 무시함으로 적는다."""
    return _back_to_list(
        user_requests.close_reset_request(
            get_db(), request_id, request.form.get("action"), session.get("user_id")
        )
    )


def _back_to_list(outcome: Outcome) -> Response:
    show_notices(outcome)
    return redirect(url_for("auth.user_list"))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "auth.user_list": user_list,
    "auth.add_user": add_user,
    "auth.delete_user": delete_user,
    "auth.approve_user": approve_user,
    "auth.reject_user": reject_user,
    "auth.handle_reset_request": handle_reset_request,
}
