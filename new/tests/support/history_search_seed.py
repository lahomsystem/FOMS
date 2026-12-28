"""이력 검색 시험용 완료 주문 만들기 — 두 시험 파일에 똑같이 복사돼 있던 준비 함수."""

from __future__ import annotations

from db import db_session
from models import Order


def seed_search_order(name: str, phone: str, *, sd_extra: dict | None = None) -> int:
    order = Order(
        received_date="2026-09-01",
        customer_name=name,
        phone=phone,
        address="서울시 검색구 1",
        product="붙박이장",
        status="COMPLETED",
        manager_name="이력담당",
        is_erp_order=True,
        erp_stage_code="COMPLETED",
        structured_data={
            "workflow": {"stage": "COMPLETED"},
            "parties": {"customer": {"name": name, "phone": phone}},
            **(sd_extra or {}),
        },
    )
    db_session.add(order)
    db_session.commit()
    return int(order.id)
