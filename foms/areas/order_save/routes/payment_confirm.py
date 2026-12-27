"""입금 확인을 적는 주소."""

from flask import jsonify, request, session

from foms.areas.order_save.service.payment_confirm import confirm_payment
from foms.core.auth import login_required, role_required


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_payment_confirm(order_id):
    """예약금 · 잔금을 받았다는 확인을 켜거나 끈다."""
    body, status = confirm_payment(
        order_id,
        read_payload=lambda: request.get_json(silent=True),
        user_id=session.get('user_id'),
        username=session.get('username'),
    )
    return jsonify(body), status
