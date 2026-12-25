"""휴대폰에서 지우고 되살리는 주소."""

from typing import Any

from flask import g, jsonify, request, session

from foms.areas.order_trash.service.mobile_delete import mobile_delete_order_response, mobile_restore_order_response
from foms.core.auth import login_required


def _read_payload() -> Any:
    """요청 본문. JSON 이 아니거나 비었으면 빈 dict."""
    return request.get_json(silent=True) or {}


@login_required
def mobile_delete_order(order_id: int):
    """휴대폰 주문 상세에서 주문 한 건을 휴지통으로 보낸다. 권한은 ORDER_SOFT_DELETE 로 본다."""
    body, status = mobile_delete_order_response(
        order_id, session.get("user_id"), getattr(g, "current_user", None), _read_payload)
    return jsonify(body), status


@login_required
def mobile_restore_order(order_id: int):
    """방금 휴대폰에서 지운 주문을 되살린다. 권한은 ORDER_SOFT_DELETE 로 본다."""
    body, status = mobile_restore_order_response(
        order_id, session.get("user_id"), getattr(g, "current_user", None))
    return jsonify(body), status
