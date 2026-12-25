"""도면 작업실 목록에 올릴 주문을 찾고, 보일 줄을 골라 쪽으로 나누는 규칙."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from foms.areas.drawing_workbench.queries.list_page import (
    find_focus_order,
    order_search_clause,
    read_queue,
    workbench_orders,
)
from foms.areas.drawing_workbench.queries.read_model import (
    fetch_production_tab_order_ids,
    hydrate_with_production_count,
)
from foms.areas.drawing_workbench.service.list_ask import ListAsk
from foms.areas.drawing_workbench.service.list_filter import _filter_workbench_rows, _sort_workbench_rows
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.dashboard_cache import (
    KEY_VERSION,
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import record_phase
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_dashboard_search import search_query_tokens
from foms.services.erp_permissions import is_order_related_to_user

#: 한 쪽에 보이는 줄 수.
PER_PAGE = 25


@dataclass(frozen=True)
class FoundOrders:
    """목록에 올릴 주문과 함께 센 숫자.

    Attributes:
        orders_query: 보는 사람의 범위까지만 거른 쿼리. 날짜 판이 한 번 더 읽을 때 쓴다.
        orders: 읽은 주문.
        queue: 캐시에 둔 주문 번호와 누적 완료 수.
        as_search_clause: 시공이 끝난 주문까지 찾는 검색 조건. 검색어가 없으면 None.
        production_ids: '생산 중' 칸의 주문 번호. 다른 칸이면 비어 있다.
        production_hidden: '생산 중' 칸에서 너무 많아 보이지 않는 주문 수.
        production_count: '생산 중' 칸 숫자.
    """

    orders_query: Any
    orders: list[Any]
    queue: dict[str, Any]
    as_search_clause: Any
    production_ids: set[int]
    production_hidden: int
    production_count: int


def queue_cache_key(current_user: Any, ask: ListAsk, *, searching: bool) -> str:
    """주문 번호를 캐시에 둘 열쇠. 보는 사람 · 범위 · 검색어가 다르면 열쇠도 다르다."""
    parts = {
        "v": KEY_VERSION,
        "uid": current_user.id if current_user else None,
        "role": getattr(current_user, "role", None) if current_user else None,
        "team": getattr(current_user, "team", None) if current_user else None,
        "mine": bool(ask.mine_only),
        "partner_org": ask.partner_org,
        "confirmed": bool(ask.include_confirmed),
    }
    # 프리랜서는 '내 것'을 다른 표에서 고른다. 직원이 막 프리랜서가 됐을 때 직원 범위로 센 값을 받지 않게 가른다.
    if is_list_freelancer(current_user):
        parts["freelancer"] = True
    if searching:
        parts["q"] = ask.q
    return build_dashboard_cache_key("drawing", "workbench_queue_ids", parts)


def find_orders(db: Any, current_user: Any, ask: ListAsk, mine_scope: Any) -> FoundOrders:
    """목록에 올릴 주문을 읽는다. 걸린 시간은 seed(번호 고르기)와 hydrate(주문 읽기)로 나눠 적는다."""
    today = get_today_kst().isoformat()
    orders_query = workbench_orders(
        db, current_user, partner_org=ask.partner_org, mine_only=ask.mine_only, mine_scope=mine_scope)
    as_search_clause = order_search_clause(search_query_tokens(ask.q_raw) if ask.q else [])
    key = queue_cache_key(current_user, ask, searching=as_search_clause is not None)
    started = time.perf_counter()
    queue = get_or_compute_dashboard_slice(
        key,
        TTL_PANEL_ROWS,
        lambda: read_queue(orders_query, include_confirmed=ask.include_confirmed, as_search_clause=as_search_clause),
        page="drawing",
        slice_name="workbench_queue_ids",
    )
    # '생산 중' 칸의 번호는 캐시에 두지 않는다. 생산 · 시공 단계가 바뀌어도 도면 캐시는 지워지지 않아 낡은 값이 남는다.
    production = fetch_production_tab_order_ids(orders_query, today=today) if ask.production_tab else {}
    order_ids = [int(x) for x in (queue.get("order_ids") or [])]
    production_ids = [int(x) for x in (production.get("order_ids") or [])]
    record_phase("seed", (time.perf_counter() - started) * 1000)

    started = time.perf_counter()
    orders, production_count = hydrate_with_production_count(
        orders_query, list(dict.fromkeys(order_ids + production_ids)), today=today)
    orders = _with_focus_order(db, orders, current_user, ask, mine_scope)
    record_phase("hydrate", (time.perf_counter() - started) * 1000)
    return FoundOrders(
        orders_query=orders_query, orders=orders, queue=queue, as_search_clause=as_search_clause,
        production_ids=set(production_ids), production_hidden=int(production.get('hidden') or 0),
        production_count=production_count,
    )


def _with_focus_order(db: Any, orders: list[Any], current_user: Any, ask: ListAsk, mine_scope: Any) -> list[Any]:
    """검색 카드가 짚은 주문이 목록에 없으면 맨 앞에 더한다. '내 것만'이면 내 주문일 때만 더한다."""
    if not ask.focus_order_id or ask.focus_order_id in {o.id for o in orders}:
        return orders
    focus_order = find_focus_order(db, ask.focus_order_id, ask.partner_org)
    if focus_order is None:
        return orders
    if ask.mine_only and not is_order_related_to_user(focus_order, current_user, scope=mine_scope):
        return orders
    return [focus_order, *orders]


def choose_rows(rows: list[dict[str, Any]], ask: ListAsk) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """고른 조건으로 거르고 정렬한 뒤, 한 쪽의 줄과 쪽 번호 값을 돌려준다."""
    rows = _filter_workbench_rows(
        rows,
        focus_order_id=ask.focus_order_id,
        mine_only=ask.mine_only,
        unread_only=ask.unread_only,
        due_today_only=ask.due_today_only,
        overdue_only=ask.overdue_only,
        dday3_only=ask.dday3_only,
        pending_only=ask.pending_only,
        assignee_filter=ask.assignee_raw.lower(),
        q=ask.q,
        production_tab=ask.production_tab,
        status_filter=ask.status,
    )
    _sort_workbench_rows(rows, ask.sort_by, ask.production_tab)
    total_count = len(rows)
    total_pages = max(1, (total_count + PER_PAGE - 1) // PER_PAGE)
    page = min(ask.page, total_pages)
    start = (page - 1) * PER_PAGE
    return rows[start:start + PER_PAGE], {
        'page': page, 'per_page': PER_PAGE, 'total_count': total_count, 'total_pages': total_pages,
        'has_prev': page > 1, 'has_next': page < total_pages,
    }
