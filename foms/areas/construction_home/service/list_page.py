"""시공 화면의 목록 — 주문을 읽고 화면에 보일 줄로 만든다."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.construction_home.queries.list_scope import find_focus_order
from foms.areas.construction_home.queries.orders import (
    apply_construction_list_scope_filter,
    apply_construction_search_filter,
    paginate_construction_orders,
    scheduled_wait_ids,
)
from foms.areas.construction_home.schemas.page import ListedOrders, PageAsk, PageShape
from foms.areas.construction_home.schemas.stages import (
    CONSTRUCTION_BROWSE_CAP,
    CONSTRUCTION_DASHBOARD_PAGE_SIZE,
    CONSTRUCTION_SEARCH_CAP,
    list_sort_for_stage,
)
from foms.areas.construction_home.service.pc_list_wait import mark_wish_dates, wish_dates_for
from foms.areas.construction_home.service.rows import build_construction_row_dtos
from foms.areas.construction_home.service.tablet_view import annotate_rows, mark_wish_rows
from foms.areas.construction_home.service.undo_screen import attach_undo
from foms.services.common.ept_b7_profile import phase
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.orders.construction_dates import attach_remaining_construction_notes
from foms.services.orders.item_construction_view import annotate_split_rows

#: 생산 단계인데 먼저 나눠 시공하는 집이 보일 수 있는 단계 칩.
_SPLIT_STAGE_CHIPS = ("시공대기", "시공중")


def read_list(db: Any, query: Query, ask: PageAsk, shape: PageShape, split_ids: Sequence[int]) -> ListedOrders:
    """화면에 놓을 주문을 읽는다."""
    stage = ask.filters.stage
    if ask.filters.focus_order_id:
        return _read_focus(db, ask)
    if ask.filters.q:
        found = apply_construction_search_filter(apply_construction_list_scope_filter(query, stage, split_ids), ask.filters.q)
        return _read_page(found, ask, CONSTRUCTION_SEARCH_CAP)
    if shape.phone == "home" or shape.tablet == "undated":  # 이 두 화면은 볼 집을 따로 읽는다
        return ListedOrders(page=ask.page, per_page=CONSTRUCTION_DASHBOARD_PAGE_SIZE)
    wait_ids: list[int] = []
    if not shape.tablet and not stage:  # PC 목록에는 날이 잡힌 시공 전 집도 싣는다
        wait_ids = scheduled_wait_ids(query, get_today_kst())
    scoped = apply_construction_list_scope_filter(query, stage, sorted(set(split_ids) | set(wait_ids)))
    return _read_page(scoped, ask, CONSTRUCTION_BROWSE_CAP, wait_ids)


def _read_focus(db: Any, ask: PageAsk) -> ListedOrders:
    """번호로 연 집 하나. 내 것만 보는 사람에게 남의 집은 없는 것으로 한다."""
    focus = find_focus_order(db, ask)
    orders = [focus] if focus and (not ask.mine_only or is_order_related_to_user(focus, ask.user)) else []
    return ListedOrders(page=1, per_page=CONSTRUCTION_DASHBOARD_PAGE_SIZE, total_pages=1, total_orders=len(orders), orders=orders)


def _read_page(query: Query, ask: PageAsk, cap: int, wait_ids: Sequence[int] = ()) -> ListedOrders:
    """고른 정렬로 한 쪽을 읽는다."""
    wanted, per_page = ask.filters, CONSTRUCTION_DASHBOARD_PAGE_SIZE
    with phase("list_query"):
        page, total_pages, total_orders, orders = paginate_construction_orders(
            query, page=ask.page, per_page=per_page, total_cap=cap,
            **list_sort_for_stage(wanted.stage, wanted.sort, wanted.sort_dir),
        )
    return ListedOrders(page, per_page, total_pages, total_orders, orders, wait_ids)


def build_rows(ask: PageAsk, shape: PageShape, listed: ListedOrders, attachments: dict[int, int],
               *, split_ids: Sequence[int], visit_day: str | None) -> list[dict[str, Any]]:
    """읽은 주문을 화면의 줄로 만든다."""
    orders, stage = listed.orders, ask.filters.stage
    # 나눠 시공하는 집의 단계는 annotate_split_rows 가 정한다. 그런 집이 있으면 단계로 거르는 일을 그 뒤로 미룬다.
    filter_later = bool(split_ids) and stage in _SPLIT_STAGE_CHIPS
    with phase("row_dtos"):
        rows = build_construction_row_dtos(orders, attachments, "" if filter_later else stage,
                                           keep_production=bool(shape.tablet) or shape.phone == "site",
                                           wait_ids=listed.wait_ids)
        if not shape.tablet and not shape.phone:
            mark_wish_dates(rows, wish_dates_for(orders))
        elif shape.tablet == "detail":
            mark_wish_rows(rows, orders)
        annotate_rows(rows)
        annotate_split_rows(rows, visit_date=visit_day)
        if filter_later:
            rows = [row for row in rows if row.get("stage") == stage]
        attach_undo(rows, orders, ask.user, get_today_kst())
        attach_remaining_construction_notes(rows)
    return rows
