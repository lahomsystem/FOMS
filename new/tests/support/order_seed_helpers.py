"""주문 · 제작 준비 함수 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, ProductionRun


def make_erp_order_id(*, status: str, stage: str) -> int:
    """메인 파이프라인 위에 깨끗이 올라와 있는 ERP 주문 1건을 만들고 id 를 돌려준다.

    id(int)만 들고 다닌다 — 요청 뒤에 ORM 객체를 만지면 세션이 끊겨 있어(DetachedInstance)
    시험이 내용과 무관한 이유로 깨진다.
    """
    order = Order(
        received_date="2026-09-01", customer_name="강제진행-고객", phone="010-7777-8888",
        address="Seoul", product="붙박이장", status=status, manager_name="Mgr",
        is_erp_order=True, structured_data={"workflow": {"stage": stage}},
    )
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def mint_current_run(order_id: int) -> ProductionRun:
    """현재 진행 중인 제작 run 1건을 연다."""
    run = ProductionRun(order_id=order_id, status="IN_PROGRESS", steps=[], defects=[],
                        is_current=True)
    db_session.add(run)
    db_session.commit()
    return run


def patch_structured_data(oid: int, **top) -> None:
    """주문 JSON 최상위 칸을 고친다(deepcopy → 재대입 → flag_modified)."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd.update(top)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def erp_order_sd() -> dict:
    """고객 · 주소 · 제품 두 줄이 든 ERP 주문 JSON."""
    return {
        "parties": {"customer": {"name": "홍길동", "phone": "010-1234-5678"}},
        "site": {"address_full": "서울시 강남구 1"},
        "items": [{"product_name": "붙박이장", "price": 1000000}, {"product_name": "수납장", "price": 500000}],
    }


def attachable_order(*, name: str = "이수취", address: str = "서울 강남구 1 101호") -> Order:
    """붙일 만한 기존 주문 1건 — 이름+주소 규칙으로 후보에 잡힌다."""
    order = Order(received_date="2026-08-01", customer_name=name, phone="010-3333-4444",
                  address=address, product="붙박이장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return order
