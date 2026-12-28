"""주문이 지나온 길 조각의 주소."""

from __future__ import annotations

from typing import Any

from flask import abort, make_response, render_template

from foms.areas.order_rules.service.timeline import load_order_timeline
from foms.core.auth import login_required
from foms.core.db import get_db
from models import Order


@login_required
def order_timeline_fragment(order_id: int) -> Any:
    """휴대폰의 주문 진행 창에 넣는 8단계 타임라인 조각(보기만 한다).

    로그인한 사람이면 누구나 본다. 주문 상세 화면과 같은 기준이다. 없거나 지웠거나 ERP 주문이 아니면 404 다.

    Args:
        order_id: 주문 번호.

    Returns:
        타임라인 HTML 조각. 브라우저가 담아 두지 않게 하고 ``X-FOMS-Fragment`` 머리글을 붙인다.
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
    body = render_template("order_detail/order_timeline_sheet_body.html", timeline=timeline)
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response
