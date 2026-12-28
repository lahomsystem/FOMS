"""보내기 전 미리 보기 주소."""

from flask import jsonify, request

from foms.areas.channel_push.queries.push_order import active_order, attachments_of
from foms.areas.channel_push.service.preview import _drawing_room_preview_payload, as_preview_payload
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.core.files import get_storage


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_channel_push_preview():
    """AS 방과 도면방으로 무엇이 나갈지 보내기 전에 보여 준다.

    Query Args:
        order_id: 주문 번호.
        push_kind: ``as``(적지 않았을 때) 또는 ``drawing_room``.

    Returns:
        200 보낼 글과 파일(모양은 ``service/preview.py``) / 400 주문 번호나 종류가 잘못됨 / 404 주문이 없음.
    """
    db = get_db()
    push_kind = (request.args.get('push_kind') or 'as').strip()
    if push_kind not in ('as', 'drawing_room'):
        return jsonify({'success': False, 'message': 'AS·도면방 PUSH 만 미리보기를 지원합니다.'}), 400
    try:
        order_id = int(request.args.get('order_id') or 0)
    except (TypeError, ValueError):
        order_id = 0
    if order_id <= 0:
        return jsonify({'success': False, 'message': 'order_id 가 없습니다.'}), 400

    order = active_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': f'주문 #{order_id}을 찾을 수 없습니다.'}), 404

    if push_kind == 'drawing_room':
        drawings = attachments_of(db, order.id, 'drawing')
        return jsonify(_drawing_room_preview_payload(order, drawings, get_storage(), db))
    return jsonify(as_preview_payload(order, attachments_of(db, order.id, 'as')))
