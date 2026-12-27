"""AS 화면 한 쪽에 보일 주문과 탭 건수를 모은다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.as_board.queries.page_orders import orders_in_tab, read_page_rows, sort_orders
from foms.areas.as_board.queries.page_search import pick_order, search_orders
from foms.areas.as_board.queries.tabs import build_as_tab_count_context, build_as_tab_query_conditions
from foms.areas.as_board.schemas.page_values import PageAsk, fit_page
from foms.services.common.ept_b7_profile import phase
from models import Order


@dataclass(frozen=True)
class PageList:
    """한 쪽의 주문과, 화면 위에 적는 건수."""

    rows: list[Order]
    as_tab_counts: dict[str, int]
    as_incomplete_summary: dict[str, int]
    as_bucket: str
    page: int
    total_pages: int
    total_orders: int


def _narrow(base_query: Any, ask: PageAsk, *, dialect_name: str) -> Any:
    """짚어서 온 주문이 있으면 그 주문만, 없으면 검색어로 좁힌다."""
    if ask.focus_order_id:
        return pick_order(base_query, ask.focus_order_id)
    if ask.compact_q:
        return search_orders(base_query, ask.filters.search_q, dialect_name=dialect_name)
    return base_query


def load_page_list(base_query: Any, ask: PageAsk, *, dialect_name: str) -> PageList:
    """탭 건수를 세고, 고른 탭의 한 쪽을 읽는다."""
    tab = ask.filters.tab
    conditions = build_as_tab_query_conditions(dialect_name=dialect_name)
    billing_filters = conditions.pop("billing_filters")
    query = _narrow(base_query, ask, dialect_name=dialect_name)
    # 비용으로 거르는 일은 건수를 세기 전에 한다. 그래야 탭 건수 · 요약 · 쪽 수가 목록과 같은 주문을 센다.
    if ask.filters.billing in billing_filters:
        query = query.filter(billing_filters[ask.filters.billing])
    with phase("tab_counts"):
        counted = build_as_tab_count_context(query, tab=tab, bucket=ask.bucket, **conditions)
    bucket = counted["as_bucket"]
    total_orders = int(counted["as_incomplete_summary"][bucket] if bucket else counted["as_tab_counts"][tab])
    page, total_pages = fit_page(ask.page, total_orders)
    query = orders_in_tab(
        query, tab, conditions=conditions, bucket_condition=counted["incomplete_buckets"].get(bucket)
    )
    query = sort_orders(query, sort_key=ask.sort_key, sort_dir=ask.sort_dir, focus_order_id=ask.focus_order_id)
    with phase("list_query"):
        rows = read_page_rows(query, page)
    return PageList(
        rows=rows,
        as_tab_counts=counted["as_tab_counts"],
        as_incomplete_summary=counted["as_incomplete_summary"],
        as_bucket=bucket,
        page=page,
        total_pages=total_pages,
        total_orders=total_orders,
    )
