"""출고 일정판의 휴대폰 화면."""

from __future__ import annotations

from typing import Any

from foms.areas.ship_assign.service.order_days import is_as_order
from foms.areas.ship_board.queries.panel import (
    _SHIPMENT_ROW_COLUMNS,
    _preload_schedule_dates,
)
from foms.areas.ship_board.service import phone_view
from foms.areas.ship_board.service.balance_badge import sees_balance
from foms.areas.ship_board.service.page_panel import PanelPart
from foms.areas.ship_board.service.page_rows import RowsPart, crew_names
from foms.areas.ship_board.service.page_scope import PageAsk
from foms.areas.ship_board.service.phone_scope import VIEW_MINE, table_args
from foms.areas.ship_board.service.phone_sheet import _is_installer
from foms.services.erp_permissions import can_edit_shipment
from foms.services.production.inspect_photo_field import attach_row_counts


def recommend_rows(ask: PageAsk, rows: RowsPart) -> list[list[Any]]:
    """휴대폰 [AS 추천]이 기준으로 보낼 줄 ``[주문 번호, 첫 시공자, 담당자]``. 차례는 PC 표와 같다.

    PC 화면은 표의 줄에서 읽으므로 비운다. '내 주문' 화면과 배정을 못 고치는 사람에게는 [AS 추천]이 없다.
    """
    if not rows.omit_pc_table or not can_edit_shipment(ask.user) or ask.freelancer or ask.phone_mine_list:
        return []
    return [[row.id, next(iter(crew_names(_document(row))), ''), row.manager_name or '']
            for row in rows.rows if not is_as_order(row)]


def _document(row: Any) -> dict[str, Any]:
    """주문 문서. 사전이 아니면 빈 것으로 본다."""
    return row.structured_data if isinstance(row.structured_data, dict) else {}


def pc_table_args(ask: PageAsk, args: dict[str, str]) -> dict[str, str]:
    """휴대폰 [저장]이 받을 PC 표의 주소 값. '내 주문' 화면이면 오늘 표를 받는다.

    Args:
        ask: 볼 것.
        args: 지금 요청의 주소 값(표와 껍데기 표식은 뺀 것).
    """
    if ask.scope is not None and (ask.scope.tabs or ask.scope.view == VIEW_MINE):
        return table_args(ask.scope, args, today=ask.today_text)
    return args


def build_ship_phone(db: Any, ask: PageAsk, panel: PanelPart, rows: RowsPart) -> dict[str, Any]:
    """휴대폰 하루 출고표 · '내 주문' · 검색 결과. 그 사람이 볼 수 없는 표시는 지운다."""
    crew = panel.crew
    phone = phone_view.build_ship_phone(
        rows=rows.rows, search_q=ask.search_q, selected_date=ask.selected_date, date_range=ask.span, today=ask.today,
        worker_settings=crew.workers, settings=crew.raw, sep_map=crew.separate, known=crew.known,
        search=lambda: phone_view.search_pairs(panel.scoped, today=ask.today, columns=_SHIPMENT_ROW_COLUMNS),
        preload=lambda orders: _preload_schedule_dates(db, orders),
        mine_user=None if ask.freelancer else ask.mine_user, scope=ask.scope,
        pending=rows.hoped_only if ask.phone_mine_list else ())
    if _is_installer(ask.user):
        phone_view.hide_outsource(phone)
    if not sees_balance(ask.user):
        phone_view.hide_balance(phone)
    attach_row_counts(db, phone, ask.user, ask.selected_date)
    return phone
