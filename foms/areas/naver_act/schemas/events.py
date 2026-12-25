"""네이버 처리가 주문 변경 이력에 남기는 이름.

이름을 더하면 ``foms/services/order_event_display.py`` 의 우리말 표에도 함께 적는다. 빠지면 화면에 '기타 변경'으로만 나와
무슨 일이었는지 알 수 없다.
"""

from __future__ import annotations

#: 네이버 주문을 우리 주문에 붙이기와 떼기.
ATTACH_EVENT_TYPE = "NAVER_ORDER_ATTACHED"
DETACH_EVENT_TYPE = "NAVER_ORDER_DETACHED"

#: 반품 거부.
RETURN_REJECT_EVENT_TYPE = "NAVER_RETURN_REJECTED"

#: 취소 · 반품 승인. 돈을 돌려준 일이라 거부와 똑같이 이력에 남긴다.
CANCEL_APPROVE_EVENT_TYPE = "NAVER_CANCEL_APPROVED"
RETURN_APPROVE_EVENT_TYPE = "NAVER_RETURN_APPROVED"
