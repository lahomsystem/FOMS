"""출고 일정판 표에 설 줄을 뽑고, 줄마다 화면이 읽을 값을 붙인다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.ship_assign.service.change_alerts import (
    build_shipment_change_banner,
    collect_shipment_change_alerts,
)
from foms.areas.ship_assign.service.order_days import (
    extract_dashboard_target_dates,
    is_as_order,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import row_names_sd, row_shows_main
from foms.areas.ship_board.queries.page import board_orders, far_rows
from foms.areas.ship_board.queries.panel import (
    SHIPMENT_ROW_COLUMNS,
    hydrate_structured_data,
    partner_pending_orders,
    preload_schedule_dates,
)
from foms.areas.ship_board.service.balance_badge import balance_paid
from foms.areas.ship_board.service.page_panel import CrewSettings, PanelPart
from foms.areas.ship_board.service.page_parts import date_span
from foms.areas.ship_board.service.page_scope import PageAsk
from foms.areas.ship_board.service.readiness import attach_ship_readiness
from foms.areas.ship_board.service.rows import (
    attach_shipment_row_kinds,
    attach_shipment_separate,
    drop_sales_delivery_as_rows,
    enrich_shipment_rows,
    sort_shipment_rows,
)
from foms.services.erp_display import apply_erp_display_fields_to_orders
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_wide_viewport_surfaces,
)
from foms.services.partners.payments import unpaid_order_ids
from foms.services.shipment.remake_board import attach_remake_visit_text
from foms.services.shipment.search_list import (
    attach_search_days,
    cancelled_rows,
    found_orders,
)
from foms.services.split_install.rows import attach_row_split

#: 한 화면에 그리는 줄 수의 끝.
_ROWS_LIMIT = 300


@dataclass(frozen=True)
class RowsPart:
    """표에 설 줄.

    Attributes:
        rows: 화면 차례로 선 주문. 화면이 읽을 값이 붙어 있다.
        hoped: 보는 날의 협력사 희망일 ``(주문, 날)``.
        hoped_only: ``hoped`` 가운데 희망일 때문에만 줄에 든 것.
        omit_pc_table: 휴대폰이라 PC 표를 그리지 않나.
        change_banner: 시공일이 바뀐 주문을 알리는 위쪽 띠.
        cancelled: 검색어에 맞는 휴지통 주문('취소' 줄).
        capped: 전체 검색 결과가 더 있나.
    """

    rows: list[Any]
    hoped: list[tuple[Any, str]]
    hoped_only: list[tuple[Any, str]]
    omit_pc_table: bool
    change_banner: Any
    cancelled: list[dict[str, Any]]
    capped: bool


def build_rows(db: Any, ask: PageAsk, panel: PanelPart) -> RowsPart:
    """보는 날(또는 기간)의 줄을 뽑아 값을 붙이고 차례를 세운다."""
    rows, capped = _picked_rows(db, ask, panel)
    order_of = {row.id: number for number, row in enumerate(rows)}
    hoped = _hoped_on_shown_days(ask, panel)
    already = {row.id for row in rows}
    hoped_only = [(order, day) for order, day in hoped if order.id not in already]
    rows = (rows + [order for order, _day in hoped_only])[:_ROWS_LIMIT]
    hydrate_structured_data(db, rows)
    rows = _with_day_values(db, ask, rows, panel.crew)
    _attach_cell_values(db, ask, rows)
    sort_shipment_rows(rows, target_date=ask.day)
    if ask.search_all:
        # 시공자 묶음 안에서 가까운 날부터 선다.
        rows.sort(key=lambda row: order_of[row.id])
    cancelled = _cancelled(db, ask)
    omit = _omits_pc_table(ask)
    # 휴대폰 새 화면도 같은 준비 배지를 읽는다.
    if ask.phone_v2 or not omit:
        attach_ship_readiness(rows, today=ask.today, **ask.day_args)
    return RowsPart(rows=rows, hoped=hoped, hoped_only=hoped_only, omit_pc_table=omit,
                    change_banner=_attach_change_alerts(db, ask, rows, omit=omit), cancelled=cancelled, capped=capped)


def crew_names(document: Any) -> list[str]:
    """주문 문서의 시공자 칸에 적힌 이름. 빈 칸은 뺀다."""
    names = (document.get('shipment') or {}).get('construction_workers') or []
    return [str(name).strip() for name in names if str(name or '').strip()]


def _picked_rows(db: Any, ask: PageAsk, panel: PanelPart) -> tuple[list[Any], bool]:
    """표에 설 주문과, 전체 검색 결과가 더 있는지."""
    if ask.search_all:
        rows, capped = found_orders(_searched(db, ask), today=ask.today, columns=SHIPMENT_ROW_COLUMNS, mine=_mine_check(ask))
        attach_search_days(rows, ask.today)
        return rows, capped
    return (_rows_from_panel(db, ask, panel) if _panel_covers(ask) else _rows_from_db(ask, panel)), False


def _cancelled(db: Any, ask: PageAsk) -> list[dict[str, Any]]:
    """검색어에 맞는 휴지통 주문. 검색하지 않을 때와 기간 안에서 찾을 때는 읽지 않는다."""
    if not ask.search_all and not (ask.searching and ask.phone_v2):
        return []
    return cancelled_rows(_searched(db, ask, trashed=True), today=ask.today, columns=SHIPMENT_ROW_COLUMNS, mine=_mine_check(ask))


def _searched(db: Any, ask: PageAsk, *, trashed: bool = False) -> Query:
    """이 사람이 볼 수 있는 주문 가운데 검색어에 맞는 것."""
    return board_orders(db, partner_org=ask.partner_org, freelancer=ask.user if ask.freelancer else None,
                        search_q=ask.search_q, trashed=trashed)


def _mine_check(ask: PageAsk) -> Callable[[Any], bool] | None:
    """'내 주문'만 볼 때 거르는 함수. 거르지 않으면 None."""
    return (lambda order: is_order_related_to_user(order, ask.user)) if ask.mine_user else None


def _panel_covers(ask: PageAsk) -> bool:
    """이미 읽은 14일 패널에서 줄을 뽑을 수 있나. 검색은 패널 밖의 날도 찾으므로 따로 읽는다."""
    first, last = ask.span or (ask.selected_date, ask.selected_date)
    return not ask.search_list and first >= ask.today_text and last <= ask.panel_end


def _rows_from_panel(db: Any, ask: PageAsk, panel: PanelPart) -> list[Any]:
    """패널 주문 가운데 보는 날에 서는 것. AS 주문은 날짜를 문서에서도 찾으므로 먼저 문서를 채운다."""
    hydrate_structured_data(db, [order for order in panel.orders if is_as_order(order)])
    first, last = ask.span or (ask.selected_date, ask.selected_date)
    return [order for order in panel.orders
            if any(first <= str(day) <= last for day in extract_dashboard_target_dates(order))]


def _rows_from_db(ask: PageAsk, panel: PanelPart) -> list[Any]:
    """패널 밖의 날이나 검색 결과의 줄을 따로 읽는다."""
    rows = far_rows(panel.scoped, day=ask.day, span=ask.span)
    return [row for row in rows if is_order_related_to_user(row, ask.user)] if ask.mine_user else rows


def _hoped_on_shown_days(ask: PageAsk, panel: PanelPart) -> list[tuple[Any, str]]:
    """보는 날의 협력사 희망일. 패널이 이미 읽은 날이면 다시 읽지 않는다. 전체 검색은 검색 결과에 이미 들어 있다."""
    if ask.search_all:
        return []
    days = date_span(*ask.span) if ask.span else [ask.selected_date]
    if set(days) <= set(ask.panel_days):
        return [(order, day) for order, day in panel.hoped if day in days]
    return partner_pending_orders(panel.scoped, days, ask.user, ask.mine_only)


def _with_day_values(db: Any, ask: PageAsk, rows: list[Any], crew: CrewSettings) -> list[Any]:
    """그날 품목 · 줄 종류 · 재시공 방문 · 별도 시공 · 시공자 이름을 붙인다. 영업과 택배가 전한 AS 줄은 검색할 때만 남긴다."""
    for row in rows:
        row.shipment_visible_items = visible_items_for_dates(row, **ask.day_args)
    preload_schedule_dates(db, rows)
    attach_shipment_row_kinds(rows, **ask.day_args)
    attach_remake_visit_text(rows, **ask.day_args)
    if not ask.search_all:
        rows = drop_sales_delivery_as_rows(rows)
    attach_row_split(rows)
    attach_shipment_separate(rows, sep_map=crew.separate, known=crew.known, today=ask.today, **ask.day_args)
    for row in rows:
        row.ship_row_workers = crew_names(row_names_sd(row))
        row.ship_row_main = row_shows_main(row)
    return rows


def _attach_cell_values(db: Any, ask: PageAsk, rows: list[Any]) -> None:
    """표 칸에 보일 글과 돈 표시(입금 대기 · 잔금 완료)를 붙인다."""
    enrich_shipment_rows(rows)
    if ask.freelancer:
        # 추천 연결에는 남의 주문 번호가 들 수 있다.
        for row in rows:
            row.shipment_as_recommendation_link = None
    unpaid = unpaid_order_ids(db, [row.id for row in rows if row.partner_org_id])
    for row in rows:
        row.partner_payment_pending = row.id in unpaid
        row.balance_paid = balance_paid(row, ask.user)
    apply_erp_display_fields_to_orders(rows)


def _omits_pc_table(ask: PageAsk) -> bool:
    """휴대폰이라 PC 표를 그리지 않나. 휴대폰 [저장]이 표만 받는 요청에는 그린다."""
    phone_shell = is_mobile_v2_shell(resolve_shell_variant_cached(ask.user.id if ask.user else None))
    return phone_shell and not wants_wide_viewport_surfaces() and not ask.pc_table_only


def _attach_change_alerts(db: Any, ask: PageAsk, rows: list[Any], *, omit: bool) -> Any:
    """시공일이 바뀐 주문에 알림을 붙이고 위쪽 띠를 준다.

    캐시에 담지 않는다. 담으면 [확인]을 누른 뒤에도 몇 분 동안 옛 알림이 남는다.
    띠의 차례가 표와 같아야 하므로 줄 차례를 세운 뒤에 부른다. 휴대폰에는 알림을 보일 자리가 없어 읽지 않는다.
    """
    alerts = {} if omit else collect_shipment_change_alerts(db, rows, getattr(ask.user, 'id', None))
    for row in rows:
        row.shipment_change_alerts = (alerts.get(row.id) or {}).get('alerts') or []
    return build_shipment_change_banner(rows, alerts)
