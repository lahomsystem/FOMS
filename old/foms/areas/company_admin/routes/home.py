"""관리자 첫 화면의 주소."""

from __future__ import annotations

from flask import render_template

from foms.core.auth import login_required, role_required

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def admin() -> str:
    """관리 화면으로 가는 단추와 채널톡 연동 지표를 보인다."""
    return render_template("company_admin/home.html")


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"admin.admin": admin}
