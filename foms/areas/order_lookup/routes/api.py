"""주문을 찾는 주소(가까운 주문 · 같은 고객의 열린 주문 · 달력에 올릴 주문)."""

from flask import current_app, jsonify, request, url_for

from foms.areas.order_lookup.service.calendar import calendar_orders_response
from foms.areas.order_lookup.service.nearby import nearby_orders_response
from foms.areas.order_lookup.service.open_for_customer import open_orders_for_customer_response
from foms.core.auth import login_required, role_required


@login_required
def api_orders_nearby():
    """AS 대시보드용 가까운 일정 검색 응답."""
    body, status = nearby_orders_response(request.args, log_warning=current_app.logger.warning, encode=jsonify)
    return body if status == 200 else (body, status)


@login_required
def api_orders():
    """캘린더/FullCalendar용 주문 이벤트 목록 API."""
    return jsonify(calendar_orders_response(request.args))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_open_orders_for_customer():
    """새 주문 안내: 같은 고객의 진행 중 주문. 본사 직원 전용(프리랜서 · 협력사는 문지기가 403)."""
    body, status = open_orders_for_customer_response(request.args, url_for=url_for)
    return jsonify(body) if status == 200 else (jsonify(body), status)
