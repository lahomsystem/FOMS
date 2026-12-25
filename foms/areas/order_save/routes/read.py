"""주문 문서를 읽는 주소."""

from flask import g, jsonify

from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.detail_payload import build_order_detail_payload_map
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.as_cycle_view import as_cycle_detail_payload
from foms.services.orders.as_drawing_files import without_drafts
from foms.services.orders.order_flag_permissions import can_toggle_factory2_flag, can_toggle_order_flags
from models import Order


@login_required
def api_get_order_structured(order_id):
    """구조화 데이터 조회(전사 공용)."""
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
            # DATA-01: If-Match(mutation_version) 낙관 잠금 토큰. 저장 시 이 값을 If-Match 로 보낸다.
            'mutation_version': getattr(order, 'mutation_version', None),
            'received_date': order.received_date or '',
            'received_time': order.received_time or '',
            'notes': order.notes or '',
            'is_self_measurement': getattr(order, 'is_self_measurement', False),
            'is_regional': getattr(order, 'is_regional', False),
            'construction_type': getattr(order, 'construction_type', None) or '',
            # ORDER-FLAG-01: 라홈시스템·지방주문 편집 가능 여부. 화면이 서버와 **같은 판정**을
            # 쓰게 내려준다 — 켤 수 있어 보이는데 저장이 무시되면 그게 더 나쁜 회귀다.
            'can_toggle_order_flags': can_toggle_order_flags(getattr(g, 'current_user', None)),
            # 라홈시스템은 영업도 바꾼다 — 지방주문과 판정이 갈라져 따로 내려준다.
            'can_toggle_factory2_flag': can_toggle_factory2_flag(getattr(g, 'current_user', None)),
            # 지방주문 AS 재상차 모달 prefill용(flat 컬럼, structured_data에는 없음).
            'shipping_scheduled_date': getattr(order, 'shipping_scheduled_date', None) or '',
            # AS 재접수 모달의 'N번째 AS' 제목·지난 건 요약용 투영
            # (SSOT: services/orders/as_cycle_view). 부트스트랩 payload 와 같은 shape.
            'as_cycle': as_cycle_detail_payload(order.structured_data),
        })
    except Exception as e:
        logger.exception("[ERP_ORDER] structured GET 오류: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
def api_get_order_detail_payload(order_id: int):
    """작업 큐 상세 패널용 경량 payload (slim structured_data + role_assignees).

    대시보드 fragment에 50행분 detail_payload를 선적재하던 것을 제거하고, 상세 패널을
    처음 열 때만 이 엔드포인트로 lazy fetch한다(fragment 크기 대폭 감소). 반환 shape는
    기존 preload(build_order_detail_payload_map 단건)와 100% 동일해 클라이언트 렌더 로직은
    변경하지 않는다. 첨부는 기존과 동일하게 2단(/attachments)에서 별도 패치한다.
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
    except Exception as e:
        logger.exception("[ERP_ORDER] detail-payload GET 오류: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500
