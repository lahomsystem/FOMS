"""수수료 설정 화면."""

from __future__ import annotations

from flask import abort, g, render_template

from foms.core.auth import login_required
from foms.services.settlement_channel_access import is_accounting_or_admin


@login_required
def sales_freelancers():
    """프리랜서 설정 화면 껍데기(목록 · 폼은 스크립트가 그린다). 회계팀 · 관리자 밖은 403."""
    user = getattr(g, "current_user", None)
    if not is_accounting_or_admin(user) or getattr(user, "partner_org_id", None) is not None:
        abort(403)
    can_edit = str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"
    return render_template("admin/sales_freelancers.html", can_edit=can_edit,
                           api_url="/api/admin/sales-freelancers")


NEW_VIEWS = {"admin.sales_freelancers": sales_freelancers}
