"""주문 저장에 쓰는 이름과 한도."""

import logging

from foms.services.orders.estimate_defaults import ERP_DRAFT_PLACEHOLDER_CUSTOMER, ERP_DRAFT_PLACEHOLDER_PRODUCT

logger = logging.getLogger("foms.api.erp_orders_structured")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 주문 통째 저장을 가리키는 규칙 이름. 저장 영수증과 주문 이벤트에 이 이름으로 남는다.
STRUCTURED_PUT_POLICY_ID = "ERP_STRUCTURED_PUT"

#: 초안이 진짜 주문이 될 때 남기는 이벤트. ``create_order()`` 가 남기는 것과 같은 종류이고,
#: 어느 길로 만들었는지는 ``via`` 칸으로 가른다.
ORDER_CREATED_EVENT = "ORDER_CREATED"

#: 초안을 처음 만들었을 때 남기는 이벤트. 진짜 주문이 될 때의 이벤트와는 다른 것이다.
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
