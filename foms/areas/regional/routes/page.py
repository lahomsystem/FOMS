"""지방 주문판과 자가실측 주문판 화면의 주소."""

from __future__ import annotations

from datetime import timedelta

from flask import g, render_template, request

from foms.areas.regional.queries.orders import load_regional_orders, load_self_measurement_orders
from foms.areas.regional.service.boards import (
    _drawing_workbench_ids,
    regional_sections,
    self_measurement_sections,
    share_status_of,
)
from foms.areas.regional.service.missing import MISSING_ORDERS_RETURN_TO, visible_missing_regional_orders
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import apply_erp_display_fields_to_orders, get_today_kst
from foms.services.measurement.drawing_transfer_cta import build_drawing_transfer_ctas
from foms.services.orders.complete_path_policy import build_complete_ctas
from foms.services.orders.order_flag_permissions import can_toggle_order_flags
from foms.services.orders.status_constants import SELF_BOARD_STATUS, STATUS


@login_required
def regional_dashboard() -> str:
    """지방 주문 관리 대시보드."""
    db = get_db()
    user = getattr(g, "current_user", None)
    search_query = request.args.get("search_query", "").strip()
    orders = load_regional_orders(db, search_query)
    apply_erp_display_fields_to_orders(orders)
    today = get_today_kst()
    sections = regional_sections(orders, today)
    return render_template(
        "measurement/regional_dashboard.html",
        drawing_ctas=build_drawing_transfer_ctas(db, orders, user),
        # 완료 버튼의 경로 · 막는 까닭은 서버가 정한다. 화면과 서버가 같은 잣대를 쓴다.
        complete_ctas=build_complete_ctas(orders, user),
        drawing_workbench_ids=_drawing_workbench_ids(orders),
        share_status=share_status_of(db, sections, user),
        **sections,
        missing_regional_orders=visible_missing_regional_orders(db, user),
        open_missing_regional_orders=request.args.get("missing") == "1",
        can_fix_missing_regional_orders=can_toggle_order_flags(user),
        missing_orders_return_to=MISSING_ORDERS_RETURN_TO,
        STATUS=STATUS,
        search_query=search_query,
        today=today.strftime("%Y-%m-%d"),
        tomorrow=(today + timedelta(days=1)).strftime("%Y-%m-%d"),
    )


@login_required
def self_measurement_dashboard() -> str:
    """자가실측 대시보드."""
    db = get_db()
    user = getattr(g, "current_user", None)
    search_query = request.args.get("search_query", "").strip()
    orders = load_self_measurement_orders(db, search_query)
    apply_erp_display_fields_to_orders(orders)
    sections = self_measurement_sections(orders)
    return render_template(
        "measurement/self_measurement_dashboard.html",
        drawing_ctas=build_drawing_transfer_ctas(db, orders, user),
        # 완료 버튼의 경로 · 막는 까닭은 서버가 정한다. 화면과 서버가 같은 잣대를 쓴다.
        complete_ctas=build_complete_ctas(orders, user),
        drawing_workbench_ids=_drawing_workbench_ids(orders),
        **sections,
        search_query=search_query,
        STATUS=STATUS,
        SELF_BOARD_STATUS=SELF_BOARD_STATUS,
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "dashboards.regional_dashboard": regional_dashboard,
    "dashboards.self_measurement_dashboard": self_measurement_dashboard,
}
