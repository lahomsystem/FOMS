"""현황판 화면에 나올 주문과 숫자를 모은다."""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple

from sqlalchemy.orm import Query

from foms.areas.board.service.orders import build_orders_dashboard_queries
from foms.areas.board.queries.page import Db, linked_order, orders_on_page
from foms.areas.board.queries.weather import weather_version
from foms.areas.board.schemas.filters import OrdersDashboardFilters
from foms.areas.board.service.calendar_colors import colors_version
from foms.areas.board.service.company_load import company_separate_fingerprint
from foms.areas.board.service.rows import (
    _filter_dashboard_orders,
    _sort_dashboard_rows,
    build_orders_row_dtos,
)
from foms.areas.board.service.summary import (
    compute_orders_attachment_assignee_maps,
    compute_orders_summary_slice,
    compute_unassigned_intake_order_ids,
)
from foms.areas.board.service.tower import build_mobile_control_tower
from foms.core.cache import (
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import phase
from foms.services.erp_display import get_today_kst
from foms.services.erp_mobile_order_display import (
    batch_resolve_queue_attachment_preview_items,
)
from foms.services.order_hold.access import enabled as is_order_hold_on
from foms.services.orders.board_state_display import production_run_ids_for
from models import Order, User

PAGE_SIZE = 50


class Viewer(NamedTuple):
    """현황판을 보는 사람.

    Attributes:
        user: 로그인한 사용자.
        is_admin: 관리자인지.
        can_edit: 주문을 고칠 수 있는지.
        is_freelancer: 자기와 이어진 주문만 보는 프리랜서인지.
        fingerprint: 담아 둔 값을 사람마다 나누는 열쇠 조각.
    """

    user: User
    is_admin: bool
    can_edit: bool
    is_freelancer: bool
    fingerprint: dict[str, Any]


class Found(NamedTuple):
    """걸러 찾은 주문.

    Attributes:
        orders: 목록에 나올 주문의 조회. 쪽으로 자르기 전이다.
        counted: 단계별 건수를 세는 조회.
        today: 거를 때 쓴 오늘(한국 날짜).
        today_iso: `today` 를 글로 적은 것.
        page: 보여 줄 쪽(1부터).
        total: 찾은 주문 수.
    """

    orders: Query
    counted: Query
    today: datetime.date
    today_iso: str
    page: int
    total: int

    @property
    def pages(self) -> int:
        """전체 쪽 수."""
        return (self.total + PAGE_SIZE - 1) // PAGE_SIZE


def chosen_filters(filters: OrdersDashboardFilters) -> dict[str, str]:
    """화면에서 고른 조건. 화면에 그릴 때와 담아 둔 값의 열쇠를 만들 때 함께 쓴다."""
    return {
        "urgent": filters.urgent,
        "has_alert": filters.has_alert,
        "alert_type": filters.alert_type,
        "q": filters.q,
        "team": filters.team,
        "mine": "1" if filters.mine else "",
    }


def find_orders(db: Db, viewer: Viewer, filters: OrdersDashboardFilters, page: int) -> Found:
    """주소의 조건에 맞는 주문을 찾아 몇 건인지 센다."""
    orders, counted, today, today_iso = build_orders_dashboard_queries(db, viewer.user, viewer.is_admin, filters)
    return Found(orders, counted, today, today_iso, page, orders.count())


def page_orders(db: Db, viewer: Viewer, filters: OrdersDashboardFilters, found: Found) -> list[dict[str, Any]]:
    """한 쪽에 나올 주문을 읽어 거르고 줄 세운다.

    급한 표와 팀은 SQL 로 다 가리지 못해 읽은 뒤에 한 번 더 거른다. 그래서 한 쪽이 50건보다 적을 수 있다.
    """
    orders = orders_on_page(found.orders, found.page, PAGE_SIZE)
    wanted = filters.focus_order_id
    if wanted and wanted not in {order.id for order in orders}:
        order = linked_order(db, wanted, filters.partner_org, viewer.user if viewer.is_freelancer else None)
        if order is not None:
            orders = [order, *orders]
    kept = _filter_dashboard_orders(orders, filters.has_alert, filters.alert_type, filters.team, viewer.is_admin, wanted)
    return _sort_dashboard_rows(kept, filters.sort, filters.sort_dir, filters.risk, filters.hold)


def stage_counts(viewer: Viewer, filters: OrdersDashboardFilters, found: Found) -> dict[str, Any]:
    """숫자판(`kpis`)과 단계별 건수(`process_steps`)를 준다. 잠시 담아 둔 값이 있으면 그것을 쓴다.

    세는 주문을 바꾸는 조건은 모두 열쇠에 넣는다. 하나라도 빠지면 조건을 바꿔도 앞서 센 숫자가 나온다.
    '오늘' 조건은 날이 바뀌면 다른 주문을 세므로 날짜를 넣는다. 보류를 켜면 담는 수가 늘어 열쇠의 번호가 다르다.
    """
    summary_fp = {
        "v": 6 if is_order_hold_on() else 5,
        "user": viewer.fingerprint,
        "filters": {
            "mine": "1" if filters.mine else "",
            "q": filters.q,
            "team": filters.team,
            "today": found.today_iso if filters.today == "1" else "",
            "date": filters.date,
            "field": filters.field if filters.date else "",
            "risk": filters.risk,
            "status": filters.status,
            "partner_org": filters.partner_org,
        },
    }
    summary_key = build_dashboard_cache_key("orders", "summary_counts", summary_fp)
    return get_or_compute_dashboard_slice(
        summary_key, TTL_SUMMARY_COUNTS, lambda: compute_orders_summary_slice(found.counted),
        page="orders", slice_name="summary_counts",
    )


def page_rows(
    db: Db, viewer: Viewer, filters: OrdersDashboardFilters, page: int, shown: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """`page_orders` 가 고른 주문을 화면에 그릴 줄로 만든다."""
    orders = [item["_order"] for item in shown]
    documents = {item["_order"].id: item["_sd"] for item in shown}
    file_counts, names = _files_and_names(db, viewer, filters, page, orders, documents)
    # '담당 미지정' 표는 담당을 정하면 바로 사라져야 하므로 담아 두지 않고 그때그때 읽는다.
    unassigned = compute_unassigned_intake_order_ids(db, orders, documents)
    with phase("board_run_ids"):
        in_production = production_run_ids_for(db, orders, documents)
    with phase("row_dtos"):
        return build_orders_row_dtos(
            orders, documents, file_counts, names, viewer.user,
            unassigned_intake_ids=unassigned, production_run_ids=in_production,
        )


def _files_and_names(
    db: Db, viewer: Viewer, filters: OrdersDashboardFilters, page: int,
    orders: list[Order], documents: dict[int, dict[str, Any]],
) -> tuple[dict[int, int], dict[int, str]]:
    """주문마다 붙은 파일 수와 담당자 이름. 잠시 담아 둔 값이 있으면 그것을 쓴다."""
    key = build_dashboard_cache_key("orders", "attachment_assignee_maps", {
        "v": 1,
        "user": viewer.fingerprint,
        "filters": {
            "stage": filters.stage,
            **chosen_filters(filters),
        },
        "page": page,
        "order_ids": [order.id for order in orders],
    })
    return with_number_keys(get_or_compute_dashboard_slice(
        key, TTL_ATTACHMENT_COUNT_MAP, lambda: compute_orders_attachment_assignee_maps(db, orders, documents),
        page="orders", slice_name="attachment_assignee_maps",
    ))


def with_number_keys(maps: dict[str, dict[str, Any]]) -> tuple[dict[int, int], dict[int, str]]:
    """`compute_orders_attachment_assignee_maps` 의 두 표를 번호로 찾게 바꾼다. 담아 두는 값은 열쇠가 글자뿐이다."""
    return (
        {int(order_id): count for order_id, count in maps["att_counts"].items()},
        {int(user_id): name for user_id, name in maps["user_map"].items()},
    )


def add_photos(db: Db, rows: list[dict[str, Any]]) -> None:
    """줄마다 미리 볼 사진과 그 주소를 넣는다."""
    photos = batch_resolve_queue_attachment_preview_items(db, [row["id"] for row in rows])
    for row in rows:
        items = photos.get(row["id"], [])
        row["attachment_preview_items"] = items
        row["attachment_preview_urls"] = [item["view"] for item in items if item.get("view")]


def phone_home(db: Db, viewer: Viewer, today_iso: str, only_mine: bool) -> dict[str, Any]:
    """휴대폰 홈에 그릴 값을 준다. 잠시 담아 둔 값이 있으면 그것을 쓴다.

    달력 색과 날씨가 바뀌면 바로 보이도록 그 판 번호를 열쇠에 넣는다.
    """
    key = build_dashboard_cache_key("orders", "mobile_control_tower", {
        "v": 8,
        "user": viewer.fingerprint,
        "separate": company_separate_fingerprint(viewer.user),
        "date": today_iso,
        "mine": only_mine,
        "colors": colors_version(db),
        "weather": weather_version(db),
    })
    return get_or_compute_dashboard_slice(
        key, TTL_SUMMARY_COUNTS,
        lambda: build_mobile_control_tower(db, viewer.user, today=get_today_kst(), mine_only=only_mine),
        page="orders", slice_name="mobile_control_tower",
    )
