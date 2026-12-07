"""네이버 첨부 시험용 주문 1건 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

from db import db_session
from models import Order


def make_order_id(name: str = "김고객", phone: str = "010-1111-2222") -> int:
    order = Order(received_date="2026-08-01", customer_name=name, phone=phone,
                  address="서울시 강남구 테헤란로 152", product="붙박이장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return int(order.id)
