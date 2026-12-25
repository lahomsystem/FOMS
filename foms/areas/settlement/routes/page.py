"""정산 화면을 여는 주소."""

from __future__ import annotations

from flask import Response, abort, make_response, render_template, request

from foms.areas.settlement.schemas import DEPARTMENTS
from foms.core.auth import current_user, is_accounting_or_admin, login_required
from foms.core.company import current_company
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value

__all__ = ["NEW_VIEWS"]


@login_required
def settlement_page() -> Response:
    """정산 화면의 틀. 탭을 바꾸며 조각만 달라고 하면 본문만, 주소로 바로 열면 온 화면을 준다.

    금액은 싣지 않는다. 화면이 열린 뒤 탭마다 따로 불러온다.
    """
    if not is_accounting_or_admin(current_user()):
        abort(403)
    # 네이버 정산은 협력사별로 나눌 수 없어서, 협력사를 골라 둔 동안에는 그 탭을 아예 내보내지 않는다.
    partner_chosen = bool(partner_filter_value(request))
    response = make_response(
        render_template(
            "settlement/body.html" if wants_erp_shell_tab_body(request) else "settlement/page.html",
            erp_sub_nav_active="settlement",
            company=current_company(),
            department_options=DEPARTMENTS,
            can_view_channel_settlement=not partner_chosen,
            partner_channel_scope=partner_chosen,
        )
    )
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_settlement_page.erp_settlement_dashboard": settlement_page}
