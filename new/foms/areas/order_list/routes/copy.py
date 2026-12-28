"""고른 주문을 복사하는 주소."""

from flask import jsonify, request, session

from foms.areas.order_list.service.copy_request import copy_orders_response
from foms.core.auth import login_required, role_required


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def copy_orders():
    """고른 주문을 새 주문 번호로 복사한다."""
    body, status = copy_orders_response(request.get_json, session.get("user_id"))
    return jsonify(body), status
