"""주문 문서를 읽는 주소."""

from flask import g, jsonify

from foms.areas.order_rules.service.flag_permissions import (
    can_toggle_factory2_flag,
    can_toggle_order_flags,
)
from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.detail_payload import build_order_detail_payload_map
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.as_cycle_view import as_cycle_detail_payload
from foms.services.orders.as_drawing_files import without_drafts
from models import Order


@login_required
def api_get_order_structured(order_id):
    """주문 문서와 화면이 함께 쓰는 주문 줄의 칸을 준다. 로그인한 사람이면 누구나 읽는다."""
    db = get_db()
    try:
        order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        _updated_at = getattr(order, 'structured_updated_at', None)
        return jsonify({
            'success': True,
            'order_id': order.id,
            'raw_order_text': order.raw_order_text,
            'structured_data': without_drafts(order.structured_data),  # 보내기 전 AS 도면 파일은 싣지 않는다
            'structured_schema_version': order.structured_schema_version,
            'structured_confidence': order.structured_confidence,
            'structured_updated_at': _updated_at.strftime('%Y-%m-%d %H:%M:%S') if _updated_at is not None else None,
            # 판 번호. 저장할 때 머리글 If-Match 로 이 값을 보내면 그 사이에 남이 고쳤는지 알 수 있다.
            'mutation_version': getattr(order, 'mutation_version', None),
            'received_date': order.received_date or '',
            'received_time': order.received_time or '',
            'notes': order.notes or '',
            'is_self_measurement': getattr(order, 'is_self_measurement', False),
            'is_regional': getattr(order, 'is_regional', False),
            'construction_type': getattr(order, 'construction_type', None) or '',
            # 둘째 공장 · 지방주문 표시를 바꿀 수 있는지. 화면이 서버와 같은 판정을 쓰도록 준다.
            # 켤 수 있어 보이는데 저장이 무시되면 그것이 더 나쁘다.
            'can_toggle_order_flags': can_toggle_order_flags(getattr(g, 'current_user', None)),
            # 둘째 공장 표시는 영업도 바꾼다. 지방주문과 판정이 달라 따로 준다.
            'can_toggle_factory2_flag': can_toggle_factory2_flag(getattr(g, 'current_user', None)),
            # 지방주문 AS 를 다시 실을 때 창에 미리 채울 날짜. 주문 줄에만 있고 문서에는 없다.
            'shipping_scheduled_date': getattr(order, 'shipping_scheduled_date', None) or '',
            # AS 를 다시 접수하는 창의 '몇 번째 AS' 제목과 지난 건 요약. 처음 화면에 싣는 것과 모양이 같다.
            'as_cycle': as_cycle_detail_payload(order.structured_data),
        })
    except Exception as e:  # noqa: BLE001 — 어디서 실패하든 화면이 읽는 500 답을 준다
        logger.exception("[ERP_ORDER] structured GET 오류: %s", e)
        return jsonify({'success': False, 'message': '주문 내용을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_get_order_detail_payload(order_id: int):
    """할 일 목록의 상세 창에 쓸 가벼운 주문 자료(줄인 문서와 맡은 사람)를 준다.

    현황판이 줄마다 미리 싣지 않고 상세 창을 처음 열 때만 이 주소로 받는다.
    첨부는 여기 싣지 않고 화면이 따로 받는다.
    """

    db = get_db()
    try:
        order = (
            db.query(Order)
            .filter(Order.id == order_id, Order.not_deleted_filter())
            .first()
        )
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = build_order_detail_payload_map(db, [order]).get(order_id)
        if payload is None:
            return jsonify({'success': False, 'message': '상세 데이터를 만들 수 없습니다.'}), 500
        return jsonify(payload)
    except Exception as e:  # noqa: BLE001 — 어디서 실패하든 화면이 읽는 500 답을 준다
        logger.exception("[ERP_ORDER] detail-payload GET 오류: %s", e)
        return jsonify({'success': False, 'message': '주문 내용을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
