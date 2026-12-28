"""주문 시험 준비 · 조회 도우미 — 여러 시험 파일에 똑같이 복사돼 있던 짧은 함수를 한 곳에 모았다.

각 시험 파일이 ``from tests.support.order_test_helpers import fresh_orders as _fresh`` 처럼 불러 쓴다.
"""

from __future__ import annotations

import copy

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderAttachment, OrderEvent, ProductionRun, SecurityLog


def make_mine_order(manager: str, status: str, **sd) -> Order:
    return Order(
        received_date="2026-10-06",
        customer_name="C",
        phone="010-0000-0000",
        address="A",
        product="P",
        status=status,
        is_erp_order=True,
        manager_name=manager,
        structured_data=sd,
    )


def make_rail_order(name: str, build: str, *, regional: bool = False, loading: str | None = None) -> int:
    sd = {"schedule": {"construction": {"date": build}},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": "PRODUCTION"},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="PRODUCTION", manager_name="영업가짜", is_erp_order=True,
                  erp_stage_code="PRODUCTION", erp_construction_date=build, is_regional=regional,
                  shipping_scheduled_date=loading, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def fresh_orders(order_ids: list[int]) -> list[Order]:
    """expire_on_commit reload 잡음 제거: 측정 전 1회 쿼리로 행 전체 적재."""
    return (
        db_session.query(Order)
        .filter(Order.id.in_(order_ids))
        .order_by(Order.id.asc())
        .all()
    )


def order_events(order_id: int, event_type: str) -> list[OrderEvent]:
    """해당 주문의 이벤트를 생성순으로 반환."""
    db_session.expire_all()
    return (
        db_session.query(OrderEvent)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == event_type)
        .order_by(OrderEvent.id.asc())
        .all()
    )


def production_runs(order_id: int) -> list[ProductionRun]:
    return (
        db_session.query(ProductionRun)
        .filter(ProductionRun.order_id == order_id)
        .order_by(ProductionRun.created_at.asc())
        .all()
    )


def last_structured_save_log(order_id: int) -> SecurityLog:
    """해당 주문의 마지막 저장 감사 행."""
    return (
        db_session.query(SecurityLog)
        .filter(SecurityLog.action == "ORDER_STRUCTURED_SAVED", SecurityLog.target_id == order_id)
        .order_by(SecurityLog.id.desc())
        .first()
    )


def make_construction_attachment(order_id: int, name: str) -> int:
    att = OrderAttachment(order_id=order_id, filename=name, file_type="image", category="construction",
                          file_size=10, storage_key=f"orders/{order_id}/{name}")
    db_session.add(att)
    db_session.commit()
    return att.id


def save_structured(client, order_id: int, mutate):
    """구조화 전체 저장 1회(문서를 mutate 로 바꿔서 보낸다)."""
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    mutate(sd)
    response = client.put(f"/api/orders/{order_id}/structured",
                          json={"structured_data": sd, "structured_schema_version": 1})
    assert response.status_code == 200, response.get_data(as_text=True)[:200]
    db_session.expire_all()
    return response
