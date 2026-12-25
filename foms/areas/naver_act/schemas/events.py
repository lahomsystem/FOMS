"""주문 기록에 남기는 네이버 처리 이름."""

from __future__ import annotations

#: 붙이기·되돌리기가 주문 변경 이력에 남기는 이벤트 타입 (스펙 2026-08-24 R3 = 08-19 §7 Q3 안 B).
#: **라벨 사전(``foms/services/order_event_display.py``)에 반드시 함께 등재한다.** 빠지면
#: 화면에 영문 코드가 뜨는 게 아니라 한글 "기타 변경"으로 조용히 뭉개져 다른 미등재
#: 이벤트와 구분이 안 된다(``translate_event_type_to_korean`` 의 기본값).
ATTACH_EVENT_TYPE = "NAVER_ORDER_ATTACHED"
DETACH_EVENT_TYPE = "NAVER_ORDER_DETACHED"

#: 반품 거부가 주문 변경 이력에 남기는 이벤트 타입 (T8-S3). 위와 **같은 규율** —
#: 라벨 사전에 등재하지 않으면 화면이 "기타 변경"으로 조용히 뭉갠다.
RETURN_REJECT_EVENT_TYPE = "NAVER_RETURN_REJECTED"

#: 취소·반품 **승인**이 주문 변경 이력에 남기는 이벤트 타입 (T9). 거부만 이력에 남고
#: 환불은 안 남으면 장부가 한쪽으로 기운다 — 돈이 나간 사실이 워크벤치 밖에서 읽혀야 한다.
CANCEL_APPROVE_EVENT_TYPE = "NAVER_CANCEL_APPROVED"
RETURN_APPROVE_EVENT_TYPE = "NAVER_RETURN_APPROVED"
