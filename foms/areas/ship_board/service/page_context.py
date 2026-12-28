"""출고 일정판 템플릿이 받을 값을 모은다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.ship_board.service.page_panel import PanelPart
from foms.areas.ship_board.service.page_parts import panel_off_names
from foms.areas.ship_board.service.page_rows import RowsPart
from foms.areas.ship_board.service.page_scope import PageAsk
from foms.areas.ship_board.service.page_tablet import TabletPart
from foms.areas.ship_board.service.request_board import build_request_board
from foms.services.common.geocode_config import KAKAO_JS_API_KEY
from foms.services.erp_permissions import (
    can_edit_construction_schedule,
    can_edit_erp,
    can_edit_shipment,
)
from foms.services.partners.schedule_request import shipment_pending_requests
from foms.services.shipment.remake_board import build_remake_board


@dataclass(frozen=True)
class PhonePart:
    """휴대폰이 받을 값과 화면이 이어 갈 주소.

    Attributes:
        screen: 휴대폰 화면 자료. 휴대폰 화면이 아니면 None.
        recommend_rows: [AS 추천]이 기준으로 보낼 줄.
        pc_table_url: 휴대폰 [저장]이 PC 표를 받을 주소.
        excel_url: [엑셀 저장] 주소.
    """

    screen: dict[str, Any] | None
    recommend_rows: list[list[Any]]
    pc_table_url: str
    excel_url: str


def read_partner_requests(db: Any, ask: PageAsk, rows: RowsPart) -> list[dict[str, Any]] | None:
    """협력사 희망일 판에 설, 확정을 기다리는 주문. 회사 전체 판을 그리지 않는 화면이면 None.

    프리랜서는 회사 전체 일을 보지 않고, 휴대폰에는 판을 그릴 자리가 없다.
    """
    return None if ask.freelancer or rows.omit_pc_table else shipment_pending_requests(db)


def build_context(db: Any, ask: PageAsk, panel: PanelPart, rows: RowsPart, *, tablet: TabletPart, phone: PhonePart,
                  requests: list[dict[str, Any]] | None) -> dict[str, Any]:
    """템플릿이 받을 값 모두."""
    return {
        **_asked_values(ask),
        **_right_values(ask),
        **_panel_values(panel),
        **_row_values(rows, tablet),
        **_company_boards(db, ask, panel, requests),
        "ship_pc_table_src": phone.pc_table_url,
        "ship_xlsx_url": phone.excel_url,
        "ship_as_rec_rows": phone.recommend_rows,
        "ship_phone": phone.screen,
        "kakao_js_key": KAKAO_JS_API_KEY,
    }


def _asked_values(ask: PageAsk) -> dict[str, Any]:
    """볼 날짜와 볼 범위."""
    return {
        "selected_date": ask.selected_date,
        "search_q": ask.search_q,
        "search_all": ask.search_all,
        "date_from": ask.date_from,
        "date_to": ask.date_to,
        "use_date_range": ask.use_range,
        "today_date": ask.today_text,
        "erp_mine_only": ask.mine_only,
        "is_construction_team": ask.is_construction,
        "shipment_freelancer_view": ask.freelancer,
    }


def _right_values(ask: PageAsk) -> dict[str, Any]:
    """이 사람이 고칠 수 있는 것. 저장하는 주소의 문지기와 같은 함수로 가린다."""
    edits_orders = can_edit_erp(ask.user)
    return {
        "can_edit_erp": edits_orders,
        "can_edit_shipment": can_edit_shipment(ask.user),
        # 시공팀은 주문 수정 링크와 시공일 변경 [확인]을 쓰지 않는다.
        "can_edit_order_here": bool(edits_orders) and not ask.is_construction,
        "can_set_construction_schedule": can_edit_construction_schedule(ask.user),
    }


def _panel_values(panel: PanelPart) -> dict[str, Any]:
    """14일 패널."""
    return {
        "construction_panel_dates": panel.construction_dates,
        "ship_off_names": panel_off_names(panel.crew.workers, panel.construction_dates),
        "remaining_panel_dates": panel.remaining_dates,
    }


def _row_values(rows: RowsPart, tablet: TabletPart) -> dict[str, Any]:
    """표의 줄과 넓은 화면의 묶음."""
    return {
        "rows": rows.rows,
        "search_capped": rows.capped,
        "search_cancelled": rows.cancelled,
        "shipment_change_banner": rows.change_banner,
        "ship_omit_pc_table": rows.omit_pc_table,
        "ship_ready_col": not rows.omit_pc_table,
        "tablet_day_sheet": tablet.sheet,
        "pc_card_rows": tablet.cards,
        "shipment_team_group_meta": tablet.group_meta,
    }


def _company_boards(db: Any, ask: PageAsk, panel: PanelPart, requests: list[dict[str, Any]] | None) -> dict[str, Any]:
    """회사 전체를 보는 판 둘(협력사 희망일 2주 판 · 맨 위 재시공 묶음)."""
    if requests is None:
        return {"partner_pending_requests": [], "partner_request_board": None, "remake_board": None}
    return {
        "partner_pending_requests": requests,
        "partner_request_board": build_request_board(db, requests, panel.hoped, panel.remaining_dates, ask.today),
        "remake_board": build_remake_board(db, [worker.get('name') for worker in panel.crew.workers]),
    }
