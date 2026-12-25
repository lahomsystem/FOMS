"""통화 기록과 QR 그림의 주소."""

from __future__ import annotations

from flask import Response, jsonify, request, session, url_for

from foms.areas.order_detail.service.call_log import log_call_response
from foms.areas.order_detail.service.qr import order_qr_svg
from foms.core.auth import login_required
from foms.core.db import get_db

_CACHE_CONTROL = "private, max-age=3600"


def build_order_mobile_url(order_id: int) -> str:
    """휴대폰 주문 상세의 전체 주소."""
    return url_for(
        "erp_dashboard.erp_order_mobile_detail", order_id=order_id, _external=True
    )


def render_order_qr_svg(order_id: int) -> Response:
    """휴대폰 주문 상세 주소를 담은 QR 그림 답. 주문이 없으면 404 글을 답한다."""
    svg = order_qr_svg(get_db(), order_id, build_order_mobile_url)
    if svg is None:
        return Response("order not found", status=404, mimetype="text/plain")

    resp = Response(svg, mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = _CACHE_CONTROL
    return resp


@login_required
def api_order_call_log(order_id):
    """주문 통화 결과를 적는다. 권한은 적는 쪽에서 주문 수정 권한으로 본다."""
    body, status, headers = log_call_response(
        order_id,
        session.get("user_id"),
        session.get("username"),
        lambda: request.get_json(silent=True) or {},
        request.headers.get,
    )
    resp = jsonify(body)
    resp.headers.update(headers)
    return resp, status


@login_required
def api_order_qr_svg(order_id):
    """휴대폰 주문 상세로 가는 QR 그림."""
    return render_order_qr_svg(order_id)
