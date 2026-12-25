"""고치기 화면이 처음 열릴 때 스크립트에 넘길 값을 만든다."""

from foms.core.db import get_db
from foms.services.integrations.naver_commerce.constants import LINKED_MARKER_KEY, SOURCE_MARKER
from foms.services.integrations.naver_commerce.dock import build_dock_payload
from foms.services.order_attachment_permissions import can_manage_order_attachments
from foms.services.orders.as_cycle_view import as_cycle_detail_payload
from foms.services.orders.as_drawing_files import without_drafts


def _attachment_permissions(order, user):
    """이 사람이 첨부 파일을 다룰 수 있는지 화면에 알려 줄 값."""
    try:
        current_user_id = int(getattr(user, 'id', None))
    except (TypeError, ValueError):
        current_user_id = None
    return {
        'current_user_id': current_user_id,
        'is_admin': getattr(user, 'role', None) == 'ADMIN',
        'is_order_manager': can_manage_order_attachments(user, order),
    }


def build_erp_order_bootstrap(order, user=None):
    """화면이 열리자마자 스크립트가 쓸 주문 값. 다시 받아 오지 않아도 바로 그릴 수 있다.

    `/api/orders/<id>/structured` 의 답과 칸이 같아야 한다. 다르면 처음 열었을 때와 새로 받았을 때의 화면이 갈린다.
    """

    updated_at = getattr(order, 'structured_updated_at', None)
    updated_at_str = updated_at.strftime('%Y-%m-%d %H:%M:%S') if updated_at is not None else None
    payload = {
        'success': True,
        'order_id': order.id,
        'raw_order_text': order.raw_order_text or '',
        'structured_data': without_drafts(order.structured_data or {}),  # 보내기 전 AS 도면 파일은 싣지 않는다
        'structured_schema_version': getattr(order, 'structured_schema_version', None),
        'structured_confidence': getattr(order, 'structured_confidence', None),
        'structured_updated_at': updated_at_str,
        # 저장할 때 함께 보내는 번호. 빠지면 다른 사람이 먼저 고친 것을 모르고 덮어쓴다.
        'mutation_version': getattr(order, 'mutation_version', None),
        'received_date': order.received_date or '',
        'received_time': order.received_time or '',
        'notes': order.notes or '',
        'is_self_measurement': getattr(order, 'is_self_measurement', False),
        'is_regional': getattr(order, 'is_regional', False),
        'construction_type': getattr(order, 'construction_type', None) or '',
        # 지방 주문의 AS 물건을 다시 싣는 창이 쓴다.
        'shipping_scheduled_date': getattr(order, 'shipping_scheduled_date', None) or '',
        # AS 를 다시 접수하는 창의 'N번째 AS' 제목과 지난 AS 요약.
        'as_cycle': as_cycle_detail_payload(order.structured_data),
    }
    if user is not None:
        payload['attachment_permissions'] = _attachment_permissions(order, user)
    # 네이버가 만든 주문이거나, 직접 등록한 주문에 네이버 결제를 이은 것이면 네이버 원본을 함께 싣는다.
    # 다른 주문은 네이버 연결을 찾는 SQL 을 내지 않는다.
    document = order.structured_data or {}
    if document.get('source') == SOURCE_MARKER or document.get(LINKED_MARKER_KEY):
        # 네이버 작업 화면 주소는 볼 수 있는 사람에게만 실린다. 그래서 보는 사람을 넘긴다.
        payload['naver_origin'] = build_dock_payload(get_db(), order, viewer=user)
    return payload
