"""주문이 지나온 길 조각의 주소."""

from __future__ import annotations

from typing import Any

from flask import abort, make_response, render_template

from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.order_timeline_v3 import load_order_timeline
from models import Order


@login_required
def order_timeline_fragment(order_id: int) -> Any:
    """주문 360° 8단계 타임라인 fragment (모바일 v2 타임라인 바텀시트 · 읽기 전용).

    로그인 사용자면 누구나 조회 가능(기존 erp_order_mobile_detail·events.py의
    주문 열람 계약과 동일). ERP 주문·미삭제 건이 아니면 404. 이벤트/생성자
    조회는 load_order_timeline(단일 쿼리+배치 조회, N+1 없음)으로 공용화됐다.

    Args:
        order_id: 주문 PK.

    Returns:
        타임라인 HTML fragment 응답(no-store, X-FOMS-Fragment).
    """
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.is_erp_order.is_(True), Order.not_deleted_filter())
        .first()
    )
    if order is None:
        abort(404)

    timeline = load_order_timeline(db, order)
    body = render_template("orders/partials/order_timeline_sheet_body.html", timeline=timeline)
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response
