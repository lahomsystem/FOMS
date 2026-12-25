"""고치기 화면이 처음 열릴 때 스크립트에 넘길 값을 만든다."""

from foms.core.db import get_db
from foms.services.integrations.naver_commerce.constants import LINKED_MARKER_KEY, SOURCE_MARKER
from foms.services.integrations.naver_commerce.dock import build_dock_payload
from foms.services.order_attachment_permissions import can_manage_order_attachments
from foms.services.orders.as_cycle_view import as_cycle_detail_payload
from foms.services.orders.as_drawing_files import without_drafts


def _build_erp_order_bootstrap(order, user=None):
    """서버 렌더 시점에 ERP Order 상세 데이터를 인라인 JSON 부트스트랩으로 제공.

    클라이언트 `/api/orders/<id>/structured` 응답과 동일한 shape를 사용해
    첫 페인트 이후 발생하던 2단계 로딩(빈 화면 → fetch → DOM 주입)을 제거한다.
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
        # DATA-01: If-Match(mutation_version) 낙관 잠금 토큰. GET /structured 와 동일 —
        # 이게 빠지면 bootstrap 으로 첫 페인트한 세션의 첫 저장이 If-Match 없이 나가
        # 낙관 잠금이 무력화된다.
        'mutation_version': getattr(order, 'mutation_version', None),
        'received_date': order.received_date or '',
        'received_time': order.received_time or '',
        'notes': order.notes or '',
        'is_self_measurement': getattr(order, 'is_self_measurement', False),
        'is_regional': getattr(order, 'is_regional', False),
        'construction_type': getattr(order, 'construction_type', None) or '',
        # GET /structured 와 동일 shape — 지방주문 AS 재상차 모달 prefill용.
        'shipping_scheduled_date': getattr(order, 'shipping_scheduled_date', None) or '',
        # GET /structured 와 동일 shape — AS 재접수 모달의 'N번째 AS' 제목·지난 건 요약.
        # 두 지점이 갈리면 첫 페인트와 새로고침 후 모달이 서로 다른 걸 그린다.
        'as_cycle': as_cycle_detail_payload(order.structured_data),
    }
    if user is not None:
        try:
            current_user_id = int(getattr(user, 'id', None))
        except (TypeError, ValueError):
            current_user_id = None
        payload['attachment_permissions'] = {
            'current_user_id': current_user_id,
            'is_admin': getattr(user, 'role', None) == 'ADMIN',
            'is_order_manager': can_manage_order_attachments(user, order),
        }
    # 네이버 수집분이 있는 주문이면 원본 도크 데이터를 동봉한다(T14-B — 추가 fetch 0).
    # 게이트는 딕셔너리 조회 두 번뿐이라 일반 주문은 링크 쿼리조차 내지 않는다(hot path 비용 0).
    #
    # 키가 둘인 이유(설계서 2026-08-28-naver-repay-origin-cancel §7): ``source`` 는 주문
    # **출처**(네이버가 만든 주문), ``naver_linked`` 는 붙이기가 켜는 **도크 게이트**다.
    # 예약금 건처럼 ERP 에 직접 등록한 주문에 재결제를 붙이면 뒤만 참이고, 그때도 도크는
    # 떠야 한다 — 붙이기가 기록한 추가결제를 읽는 코드가 이 도크 하나뿐이기 때문이다.
    naver_gate_sd = order.structured_data or {}
    if (naver_gate_sd.get('source') == SOURCE_MARKER
            or naver_gate_sd.get(LINKED_MARKER_KEY)):
        # viewer 는 워크벤치 링크(R2) 판정에만 쓴다 — ADMIN·MANAGER 가 아니거나 게이트가
        # 꺼져 있으면 payload 에 주소가 아예 실리지 않는다.
        payload['naver_origin'] = build_dock_payload(get_db(), order, viewer=user)
    return payload
