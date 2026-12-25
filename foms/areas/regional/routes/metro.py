"""수도권 주문판 화면의 주소."""

from __future__ import annotations

from flask import g, render_template, request

from foms.areas.regional.service.metro import metro_sections
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import apply_erp_display_fields_to_orders, get_today_kst
from foms.services.orders.complete_path_policy import build_complete_ctas
from foms.services.orders.status_constants import METRO_BOARD_STATUS, STATUS


@login_required
def metropolitan_dashboard() -> str:
    """수도권 주문 대시보드."""
    search_query = request.args.get("search_query", "").strip()
    sections = metro_sections(get_db(), search_query, get_today_kst())
    all_orders = [order for orders in sections.values() for order in orders]
    apply_erp_display_fields_to_orders(all_orders)
    # 완료 버튼의 경로 · 막는 까닭은 서버가 정한다. 화면과 서버가 같은 잣대를 쓴다.
    complete_ctas = build_complete_ctas(all_orders, getattr(g, "current_user", None))
    return render_template(
        "measurement/metropolitan_dashboard.html",
        complete_ctas=complete_ctas,
        **sections,
        STATUS=STATUS,
        METRO_BOARD_STATUS=METRO_BOARD_STATUS,
        search_query=search_query,
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"dashboards.metropolitan_dashboard": metropolitan_dashboard}
