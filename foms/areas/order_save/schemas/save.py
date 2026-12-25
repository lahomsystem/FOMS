"""주문 저장에 쓰는 이름과 한도."""

import logging

from foms.services.orders.estimate_defaults import ERP_DRAFT_PLACEHOLDER_CUSTOMER, ERP_DRAFT_PLACEHOLDER_PRODUCT

logger = logging.getLogger("foms.api.erp_orders_structured")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: structured PUT 저장의 mutation 정책 id(receipt policy_id·OrderEvent scope). AUTH-01 manifest
#: 는 이 엔드포인트를 STAFF_MUTATION guard 로 이미 enforce 하므로 route 는 정책 id 만 공유한다.
STRUCTURED_PUT_POLICY_ID = "ERP_STRUCTURED_PUT"

#: ERP 주력 생성 경로(draft → 승격)가 남기는 정본 생성 이벤트. ``create_order()`` 가 쓰는
#: 타입과 같고 payload ``via`` 로 경로를 구분한다(타임라인·감사 질의를 한 타입으로 통일).
ORDER_CREATED_EVENT = "ORDER_CREATED"

#: draft 행이 **처음 만들어진** 시점의 이벤트(설계 결정 ② — 승격 이벤트와 분리).
ORDER_DRAFT_CREATED_EVENT = "ORDER_DRAFT_CREATED"

#: 새 주문 화면 복원 띠의 '버리기'로 초안을 지운 시점.
ORDER_DRAFT_DISCARDED_EVENT = "ORDER_DRAFT_DISCARDED"

#: 두 이벤트 payload 의 경로 표기 — 마법사/레거시 폼(``create_order`` 경유)과 구분한다.
ERP_DRAFT_EVENT_VIA = "erp_draft"
_CUSTOMER_PLACEHOLDERS = {ERP_DRAFT_PLACEHOLDER_CUSTOMER}
_PRODUCT_PLACEHOLDERS = {ERP_DRAFT_PLACEHOLDER_PRODUCT}
_ERP_DRAFT_TOKEN_MAX_LENGTH = 128

#: 결제 확인 토글 대상 라벨(감사 문장 부연).
_PAYMENT_TYPE_LABELS = {'deposit': '예약금', 'balance': '잔금'}
