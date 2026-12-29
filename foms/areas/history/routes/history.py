"""과거 이력 화면의 주소."""

import time

from flask import Response, make_response, redirect, render_template, request, url_for
from sqlalchemy.orm import Session

from foms.areas.history.queries.history import HISTORY_DASHBOARD_PAGE_SIZE
from foms.areas.history.schemas.history import HistoryAsk, HistoryPage
from foms.areas.history.service.history import cancelled_matches, list_rows, load_page
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.common.erp_navigation_contract import ERP_SHELL_FRAGMENT_QUERY_PARAM
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    shell_marker_args,
    wants_erp_shell_tab_body,
)
from foms.services.common.fragment_revalidation import (
    RELEASE_ID,
    SHADOW_HEADER,
    SHADOW_RELEASE_HEADER,
    build_fragment_version_key,
    is_shadow_revalidation_enabled,
    record_shadow_observation,
)
from foms.services.common.menu_choice import team_defaults_fingerprint
from foms.services.common.partner_order_filter import partner_filter_args, partner_filter_value
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.dashboard_filters import parse_orders_dashboard_filters
from foms.services.orders.dashboard_read_model import build_orders_dashboard_queries
from foms.services.request_utils import get_search_query_arg
from models import User

__all__ = ["NEW_VIEWS"]

_HISTORY_ROUTE_ID = "erp_history_dashboard"

# 이 화면이 읽는 주소의 값 모두. 여기 없는 값이 오면 열쇠를 만들지 않는다.
# 빠뜨리면 조건을 바꿔도 같은 열쇠가 나와 앞서 그린 화면을 다시 쓰게 된다.
_HISTORY_KEY_ARGS = (
    "q", "search", "stage", "date_from", "date_to",
    "from_dashboard", "from_search", "page", "mine", "partner_org",
)

# 화면 내용이 달라지는 표: 주문 목록, 제품 사진, 카드의 일정, 담당자와 '내 담당'.
# 더 적으면 화면을 한 번 더 그릴 뿐이지만, 빠뜨리면 지난 화면이 그대로 보인다.
_HISTORY_KEY_TABLES = (
    "orders", "order_attachments", "order_schedule_dates", "users",
)


def _dashboard_has_search_results(db, user) -> bool:
    """같은 말로 현황판에서 찾았을 때 나오는 주문이 있는가."""
    is_admin = bool(user and getattr(user, "role", None) == "ADMIN")
    dash_q, _stats, _today, _iso = build_orders_dashboard_queries(
        db, user, is_admin, parse_orders_dashboard_filters(request)
    )
    return dash_q.limit(1).first() is not None


def _observe_fragment_version(response, user, mine_only: bool) -> None:
    """열쇠가 같으면 화면도 정말 같은지 지켜본다. 화면은 그대로 두고 머리글 두 줄만 붙인다.

    화면을 그리지 않고 '바뀐 것 없음'이라고 답해도 되는지 알아보려는 것이다.
    지켜보기를 켜지 않았거나, 셸이 부른 화면이 아니거나, 열쇠를 만들 수 없으면 아무 일도 하지 않는다.

    Args:
        response: 다 그린 답.
        user: 화면을 연 사람.
        mine_only: 내 담당 주문만 보는가.
    """
    if not is_shadow_revalidation_enabled() or not wants_erp_shell_tab_body(request):
        return
    # 고른 협력사는 쿠키에만 남아 있을 때도 있어 열쇠에 따로 넣는다.
    partner_scope = partner_filter_value(request)
    # 팀의 기본 메뉴가 바뀌면 열쇠도 바뀐다. 사람마다 고른 메뉴는 users 표가 바뀐 것으로 알 수 있다.
    route_id = f"{_HISTORY_ROUTE_ID}:menu:{team_defaults_fingerprint()}"
    key = build_fragment_version_key(
        route_id=f"{route_id}:partner:{partner_scope}" if partner_scope else route_id,
        req=request,
        user=user,
        tables=_HISTORY_KEY_TABLES,
        allowed_args=_HISTORY_KEY_ARGS,
        mine_only=mine_only,
    )
    if key is None:
        return
    response.headers[SHADOW_HEADER] = record_shadow_observation(
        key, response.get_data(), route_id=_HISTORY_ROUTE_ID
    )
    response.headers[SHADOW_RELEASE_HEADER] = RELEASE_ID


def _words(name: str) -> str:
    return (request.args.get(name) or "").strip()


def _read_ask(user: User) -> HistoryAsk:
    """주소에 적힌 값을 읽는다."""
    from_search = request.args.get("from_search") == "1"
    is_freelancer = is_list_freelancer(user)
    return HistoryAsk(
        words=get_search_query_arg("q", "search"),
        stage=_words("stage"),
        date_from=_words("date_from"),
        date_to=_words("date_to"),
        partner_org=partner_filter_value(request),
        page=max(request.args.get("page", 1, type=int), 1),
        # 통합 검색에서 왔으면 미리보기처럼 모든 주문에서 찾는다. 프리랜서만은 늘 자기 주문이다.
        mine_only=(is_freelancer or not from_search) and erp_mine_only_for_construction(request, user),
        is_freelancer=is_freelancer,
        from_dashboard=request.args.get("from_dashboard") == "1",
        from_search=from_search,
    )


def _is_on_dashboard(db: Session, user: User, ask: HistoryAsk) -> bool:
    """찾는 주문이 주문 화면에 있어 그리로 보내야 하는가. 거기서 찾지 못해 넘어온 사람은 돌려보내지 않는다."""
    if not ask.has_only_words or ask.from_dashboard or ask.from_search or ask.mine_only:
        return False
    return _dashboard_has_search_results(db, user)


@login_required
def history_dashboard() -> Response:
    """과거 이력 화면. 시공팀에게는 없는 화면이라 시공 화면으로 보낸다."""
    db, user = get_db(), current_user()
    if user.team == "CONSTRUCTION":
        return redirect(url_for("erp_construction_page.erp_construction_dashboard"))
    ask = _read_ask(user)
    if _is_on_dashboard(db, user, ask):
        kept = {**partner_filter_args(request), **shell_marker_args(request)}
        return redirect(url_for("erp_dashboard.erp_dashboard", **{"q": ask.words, "from_history": "1", **kept}))
    cancelled = cancelled_matches(db, user, ask)
    page = load_page(db, user, ask)
    return _with_headers(*_draw(user, ask, page, list_rows(db, page.orders, user), cancelled), user, ask)


def _draw(user: User, ask: HistoryAsk, page: HistoryPage, rows: list[dict], cancelled: list[dict]) -> tuple[Response, float]:
    """화면과, 그리는 데 걸린 시간(밀리초)."""
    whole, fragment = "history/page.html", "history/fragment.html"
    started = time.perf_counter()
    response = make_response(
        render_template(
            fragment if wants_erp_shell_tab_body(request) else whole,
            orders=rows,
            cancelled=cancelled,
            page=page.number,
            per_page=HISTORY_DASHBOARD_PAGE_SIZE,
            total_pages=page.total_pages,
            total_orders=page.total_orders,
            has_filter=ask.has_filter or ask.is_browsing_mine,
            from_dashboard=ask.from_dashboard,
            from_search=ask.from_search,
            can_edit_erp=can_edit_erp(user),
            auto_browse_mine=ask.is_browsing_mine,
            erp_mine_only=ask.mine_only,
        )
    )
    return response, (time.perf_counter() - started) * 1000


def _with_headers(response: Response, render_ms: float, user: User, ask: HistoryAsk) -> Response:
    apply_ept_b7_render_headers(response, route_id=_HISTORY_ROUTE_ID, render_ms=render_ms)
    _observe_fragment_version(response, user, ask.mine_only)
    apply_erp_shell_fragment_headers(response, request)
    if wants_erp_shell_tab_body(request):
        shown = {name: value for name, value in request.args.items() if name not in ("view", ERP_SHELL_FRAGMENT_QUERY_PARAM)}
        response.headers["X-FOMS-Canonical-URL"] = url_for("erp_history.history_dashboard", **shown)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_history.history_dashboard": history_dashboard,
}
