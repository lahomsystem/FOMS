"""수정 이력 화면의 주소."""

import time

from flask import Response, abort, make_response, redirect, render_template, request, url_for
from sqlalchemy.orm import Session

from foms.areas.history.queries.history import HISTORY_DASHBOARD_PAGE_SIZE
from foms.areas.history.schemas.history import HistoryAsk, HistoryPage
from foms.areas.history.service.history import list_rows, load_page, sheet_values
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
from models import Order, User

__all__ = ["NEW_VIEWS"]

# --- HB-S2a 그림자 재검증 (동작 변경 0) ------------------------------------------
# 이 라우트가 실제로 읽는 요청 인자 전량. 미등재 인자가 오면 키 생성을 포기한다
# (새 필터가 키에 반영 안 되면 필터를 바꿔도 같은 키가 나와 낡은 본문이 재사용된다).
_HISTORY_ROUTE_ID = "erp_history_dashboard"

_HISTORY_KEY_ARGS = (
    "q", "search", "stage", "date_from", "date_to",
    "from_dashboard", "from_search", "page", "mine", "partner_org",
)

# 본문이 좌우되는 테이블. orders(목록) · order_attachments(build_product_items_for_orders)
# · order_schedule_dates(큐 카드 일정) · users(담당자 표시·mine 판정).
# 과다 포함의 대가는 재렌더 한 번, 과소 포함의 대가는 조용히 낡은 화면이다.
_HISTORY_KEY_TABLES = (
    "orders", "order_attachments", "order_schedule_dates", "users",
)


def _dashboard_has_search_results(db, user) -> bool:
    """Return True when the ERP dashboard search (same predicate/scope) has any row."""
    is_admin = bool(user and getattr(user, "role", None) == "ADMIN")
    dash_q, _stats, _today, _iso = build_orders_dashboard_queries(
        db, user, is_admin, parse_orders_dashboard_filters(request)
    )
    return dash_q.limit(1).first() is not None


def _observe_fragment_version(response, user, mine_only: bool) -> None:
    """HB-S2a: 렌더 전 304 용 키가 정말 본문을 결정하는지 관측만 한다.

    응답을 바꾸지 않는다 — 진단 헤더 하나만 붙는다. 플래그가 꺼져 있거나(기본),
    셸 프래그먼트 요청이 아니거나, 키를 못 만들면(미등재 인자·Redis 없음) 아무 일도
    하지 않는다. mismatch 가 나면 그것이 "키에 빠진 축이 있다"는 증거이고,
    S2b(렌더 전 304)는 그 값이 0 이라는 관측 후에만 켠다.

    Args:
        response: 렌더가 끝난 Flask 응답.
        user: 현재 사용자.
        mine_only: 이 요청에 적용된 mine 필터 판정값.
    """
    if not is_shadow_revalidation_enabled() or not wants_erp_shell_tab_body(request):
        return
    # Namespace the key by the effective scope, including cookie-only selections.
    partner_scope = partner_filter_value(request)
    # 팀 기본 메뉴가 바뀌면 키도 바뀐다(MENUCHOICE-01 설계서 13-1) — 사람별 고른 메뉴는 users 표 버전이 이미 잡는다.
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
    """수정 이력 화면. 시공팀에게는 없는 화면이라 시공 화면으로 보낸다."""
    db, user = get_db(), current_user()
    if user.team == "CONSTRUCTION":
        return redirect(url_for("erp_construction_page.erp_construction_dashboard"))
    ask = _read_ask(user)
    if _is_on_dashboard(db, user, ask):
        kept = {**partner_filter_args(request), **shell_marker_args(request)}
        return redirect(url_for("erp_dashboard.erp_dashboard", **{"q": ask.words, "from_history": "1", **kept}))
    page = load_page(db, user, ask)
    return _with_headers(*_draw(user, ask, page, list_rows(db, page.orders, user)), user, ask)


def _draw(user: User, ask: HistoryAsk, page: HistoryPage, rows: list[dict]) -> tuple[Response, float]:
    """화면과, 그리는 데 걸린 시간(밀리초)."""
    whole, fragment = "orders/history_dashboard.html", "orders/partials/history_dashboard_fragment.html"
    started = time.perf_counter()
    response = make_response(
        render_template(
            fragment if wants_erp_shell_tab_body(request) else whole,
            orders=rows,
            page=page.number,
            per_page=HISTORY_DASHBOARD_PAGE_SIZE,
            total_pages=page.total_pages,
            total_orders=page.total_orders,
            has_filter=ask.has_filter or ask.is_browsing_mine,
            from_dashboard=ask.from_dashboard,
            from_search=ask.from_search,
            is_construction_team=False,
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


@login_required
def history_tablet_sheet(order_id: int) -> Response:
    """태블릿에서 줄을 눌렀을 때 옆에 뜨는 창. 보기만 하고, 고치려면 주문 화면으로 간다."""
    if current_user().team == "CONSTRUCTION":
        abort(404)
    if request.headers.get("Sec-Fetch-Dest") == "document":
        # 주소창에 바로 치면 모양이 없는 조각만 보이므로 주문 화면으로 보낸다.
        return redirect(url_for("order_edit.edit_order", order_id=order_id, open="erp-order"))
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
    if order is None:
        abort(404)
    response = make_response(render_template("orders/partials/history_tablet_sheet.html", **sheet_values(db, order)))
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_history.history_dashboard": history_dashboard,
    "erp_history.history_tablet_sheet": history_tablet_sheet,
}
