"""부품 표시 주소가 함께 쓰는 답 꼴과 읽기 문."""

from __future__ import annotations

from typing import Any

from flask import jsonify

from foms.areas.production_base.service.home_access import can_view_production_home
from foms.services.orders.order_mutation_policy import user_can_read_order


def ok(data: dict[str, Any]):
    """성공 답. 사람마다 다른 내용이라 브라우저나 중간 서버가 남겨 두지 못하게 한다."""
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def login_needed():
    return fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")


def refuse_reader(user: Any, message: str):
    """생산 화면을 볼 수 없는 사람에게 줄 거절 답. 볼 수 있으면 None.

    주문을 정하지 않고 묻는 읽기 범위로 본다. 우리 직원은 모든 주문을 보지만 협력사와 프리랜서는
    주문마다 볼 수 있는지가 달라서 이 문을 지나지 못한다.
    """
    if user is None:
        return login_needed()
    if not can_view_production_home(user) or not user_can_read_order(user, None):
        return fail(403, "FORBIDDEN", message)
    return None
