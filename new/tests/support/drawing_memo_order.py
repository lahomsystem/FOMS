"""도면 시험용 DRAFT 주문 1건 만들기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

from datetime import date

from db import db_session
from models import Order


def make_drawing_order_id() -> int:
    order = Order(
        received_date=date.today().strftime("%Y-%m-%d"), customer_name="시험", phone="010-0000-0000",
        address="대구", product="붙박이장", status="DRAWING", is_erp_order=True,
        structured_data={"parties": {"customer": {"name": "시험"}}, "items": [{"product_name": "몰딩 여닫이장"}]},
    )
    db_session.add(order)
    db_session.commit()
    return order.id   # 요청이 끝나면 세션이 닫혀 객체가 떨어지므로 id 만 들고 간다
