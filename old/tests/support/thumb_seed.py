"""썸네일 시험 씨앗 — 주문 · 첨부 만들기(복사본을 모았다)."""

from __future__ import annotations

from db import db_session
from models import Order, OrderAttachment


def make_thumb_order() -> Order:
    order = Order(received_date="2026-11-20", customer_name="가짜고객", phone="010-0000-0000",
                  address="가짜시", product="가짜장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return order


def attach_file(order_id: int, name: str, *, category: str = "measurement", file_type: str = "image",
                thumbnail_key: str | None = None) -> OrderAttachment:
    att = OrderAttachment(order_id=order_id, filename=name, file_type=file_type, category=category,
                          storage_key=f"orders/{order_id}/{category}/{name}", thumbnail_key=thumbnail_key,
                          file_size=10)
    db_session.add(att)
    db_session.commit()
    return att
