"""직원 화면이 협력사 주문의 옵션을 읽는 주소."""

from __future__ import annotations

from flask import g, jsonify

from foms.areas.partner_portal.service.item_options import option_review
from foms.core.db import get_db
from models import Order


def api_order_partner_options(order_id: int):
    """품목마다 협력사 옵션(지금 값 · 원문과 달라진 것) + 고를 목록."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return jsonify({"success": False, "data": None, "error": "로그인이 필요합니다."}), 401
    if getattr(user, "partner_org_id", None) is not None:
        return jsonify({"success": False, "data": None, "error": "직원 전용입니다."}), 403
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if order is None:
        return jsonify({"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}), 404
    data = option_review(db, order) if order.partner_org_id else None
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response
