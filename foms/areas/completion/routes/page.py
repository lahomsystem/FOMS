"""완료 화면을 여는 주소."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from flask import Response, make_response, render_template, request

from foms.areas.completion.service import feed
from foms.core.auth import current_user, login_required
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.files.upload_authz import category_upload_allowed
from foms.services.request_utils import get_search_query_arg

if TYPE_CHECKING:
    from models import User

__all__ = ["NEW_VIEWS"]


def _screen_values(user: User) -> dict[str, Any]:
    """화면 틀에 넘길 값. 주문은 읽지 않는다. 목록은 화면이 따로 불러온다."""
    return {
        "erp_sub_nav_active": "completion",
        "is_construction_team": getattr(user, "team", None) == "CONSTRUCTION",
        "erp_mine_only": erp_mine_only_for_construction(request, user),
        "search_q": get_search_query_arg("q", "search"),
        "focus_order_id": request.args.get("focus_order", type=int),
        "completion_view": feed.completion_view_for(user),
    }


@login_required
def completion_page() -> Response:
    """완료 화면. 탭을 바꾸며 조각만 달라고 하면 본문만, 주소로 바로 열면 온 화면을 준다."""
    user = current_user()
    values = _screen_values(user)
    template = "completion/fragment.html" if wants_erp_shell_tab_body(request) else "completion/page.html"
    started = time.perf_counter()
    response = make_response(
        render_template(
            template, **values, can_upload_construction=category_upload_allowed(user, "construction")
        )
    )
    apply_ept_b7_render_headers(
        response, route_id="erp_completion_dashboard", render_ms=(time.perf_counter() - started) * 1000
    )
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_completion_page.erp_completion_dashboard": completion_page}
