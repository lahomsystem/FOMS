"""AS 담당 기사님 폰 AS 탭 화면(시안 ``docs/design/mockups/mobile-as-installer-tab.html`` 10판).

``/erp/as`` 를 AS 담당 기사님이 폰으로 열면 사무실용 카드 목록 대신 이 화면을 그린다
(:func:`installer_phone_response`, ``as_dashboard.erp_as_dashboard`` 맨 앞에서 부른다).
목록은 ``GET /api/as/installer-board`` 를 화면이 다시 읽고, 첫 화면 값만 서버가 같이 넣는다.
상세 한 건은 ``/erp/as/installer-detail/<id>`` 조각으로 받는다.
"""
from __future__ import annotations

from typing import Any

from flask import abort, g, make_response, render_template, request

from db import get_db
from foms.areas.as_installer.routes import page as new_page
from foms.core.area import uses_new
from foms.services.as_dashboard_helpers import erp_as_scope_condition
from foms.services.attachment_sort import attachment_sort_key
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.construction.as_board import build_installer_board, is_my_as
from foms.services.construction.as_installer import account_as_installer
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.construction.as_installer_detail import build_installer_detail
from foms.services.erp_display import apply_erp_display_fields_to_orders, get_today_kst
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.web.auth import login_required
from foms.web.cs.as_dashboard import erp_as_page_bp
from models import Order, OrderAttachment


def _phone_installer(user: Any) -> bool:
    """AS 담당 기사님이 폰 셸로 보고 있는지.

    넓은 화면 쿠키(``foms_vw=wide``)만 PC 로 본다 — 첫 방문엔 쿠키가 아직 없어도 폰 셸이면 새 화면을 그린다
    (사무실용 카드가 한 번이라도 보이지 않게).
    """
    if user is None or not account_sees_as_tab(user):
        return False
    if not account_as_installer(user):  # 일반 기사님은 PC 에서도 본인 건 목록만(사무실 AS 목록을 안 연다)
        return True
    if request.cookies.get("foms_vw") == "wide":
        return False
    return is_mobile_v2_shell(resolve_shell_variant_cached(user.id))


def installer_phone_response():
    """AS 담당 기사님 폰이면 새 AS 탭 응답, 아니면 None(사무실 화면을 그대로 그린다)."""
    if uses_new("as_installer"):
        return new_page.installer_phone_response()
    user = getattr(g, "current_user", None)
    if not _phone_installer(user):
        return None
    board = build_installer_board(get_db(), user, view="date", week=None, state="open", today=get_today_kst())
    template = "cs/partials/as_installer_body.html" if wants_erp_shell_tab_body(request) else "cs/as_installer.html"
    body = render_template(template, board=board, user_name=str(getattr(user, "name", "") or "").strip())
    response = make_response(body)
    apply_erp_shell_fragment_headers(response, request)
    return response


@erp_as_page_bp.route("/as/installer-detail/<int:order_id>")
@login_required
def erp_as_installer_detail(order_id: int):
    """AS 한 건 상세 조각 — AS 담당 기사님과 시공팀이 아닌 직원(목록 API 와 같은 문)."""
    user = getattr(g, "current_user", None)
    team = str(getattr(user, "team", "") or "").strip().upper()
    if user is None or (team == "CONSTRUCTION" and not account_sees_as_tab(user)):
        abort(403)
    db = get_db()
    order = (db.query(Order).filter(Order.active_filter()).filter(erp_as_scope_condition())
             .filter(Order.id == order_id).first())
    if order is None:
        abort(404)
    if team == "CONSTRUCTION" and not account_as_installer(user) and not is_my_as(order.structured_data, user):
        abort(403)  # 일반 기사님은 본인 AS 만(사장님 12-17)
    apply_erp_display_fields_to_orders([order])
    atts = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id == order_id)
            .filter(OrderAttachment.category.in_(("as", "construction"))).all())
    atts.sort(key=attachment_sort_key)
    detail = build_installer_detail(order, user, get_today_kst(), atts, db=db)
    return render_template("cs/partials/as_installer_detail.html", d=detail)
