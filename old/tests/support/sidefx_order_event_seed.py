"""SIDEFX outbox PG 시험 — FK 를 만족할 실 Order + OrderEvent 만들기(두 시험 파일의 같은 복사본을 모았다)."""

from __future__ import annotations

from models import Order, OrderEvent


def order_event_id(session) -> int:
    """order_event_id FK 를 만족할 실 Order+OrderEvent 를 만들어 id 를 반환한다.

    worker mechanics 는 도메인 정체성과 무관하므로(브리프 A급 처방) FK 부모가 실존하는
    ORDER_EVENT 를 재사용한다(WIZARD_PENDING 은 drawing_wizard_pending 부모 필요).
    """
    order = Order(received_date="2026-07-27", customer_name="TR", phone="010-0000-0000",
                 address="서울", product="테스트")
    session.add(order)
    session.flush()
    event = OrderEvent(order_id=order.id, event_type="TEST_MARKER", payload={})
    session.add(event)
    session.flush()
    return event.id
