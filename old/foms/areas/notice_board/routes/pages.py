"""직원 공지 목록 화면."""

from __future__ import annotations

from flask import g, redirect, render_template, request, url_for

from foms.areas.notice_board.service.notices import visible_notices
from foms.core.auth import login_required
from foms.core.db import get_db

FILTERS = (("all", "전체"), ("unread", "안 읽음"))


@login_required
def notice_list():
    user = g.current_user
    if getattr(user, "partner_org_id", None):
        return redirect(url_for("partner_portal.notices"))
    items = visible_notices(get_db(), user)
    unread = sum(1 for n in items if not n.get("read"))
    current = request.args.get("filter") if request.args.get("filter") in dict(FILTERS) else "all"
    shown = [n for n in items if not n.get("read")] if current == "unread" else items
    return render_template(
        "notice_board/list.html",
        notices=shown,
        total=len(items),
        unread=unread,
        filters=FILTERS,
        current_filter=current,
        # 모바일 셸(erp_mobile_shell) 위 줄: 제목 + 뒤로 가기(기록 없으면 ERP 대시보드로).
        mobile_shell_title="공지사항",
        mobile_shell_show_back=True,
        mobile_shell_back_href=url_for("erp_dashboard.erp_dashboard"),
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "notices_web.notice_list": notice_list,
}
