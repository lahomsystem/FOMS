"""통화 기록과 QR 그림의 주소."""

from foms.areas.order_detail.queries.qr import render_order_qr_svg
from foms.areas.order_detail.service.call_log import log_call_response
from foms.core.auth import login_required


@login_required
def api_order_call_log(order_id):
    """주문 통화 결과 기록 (B1). 권한은 command ``CALL_LOGGED`` 정책(ERP_EDIT)이 handler 에서 enforce."""
    return log_call_response(order_id)


@login_required
def api_order_qr_svg(order_id):
    """주문 모바일 상세 URL QR 코드 SVG (B4)."""
    return render_order_qr_svg(order_id)
