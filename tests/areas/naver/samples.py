"""견줌 시험이 함께 쓰는 정해진 자료. 클레임 상태 · 관계 · 주문 단계를 골라 하나씩 심는다."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.services.integrations.naver_commerce.link_mirror import claim_mirror_values
from foms.services.integrations.naver_commerce.mapping import group_key_text
from models import ExternalOrderLink, Order
from tests.areas.naver.shop import PHONES, days_ago
from tests.support.naver_twin import pair

EXPECTED = "naver_repay_expected"
SETTLED = "naver_repay_settled"


def snapshot(state: str | None, order_no: str, item_no: str, *, kind: str = "CANCEL",
              amount: Any = 100000, phone: str = PHONES[0]) -> dict[str, Any]:
    """클레임 상태를 정해 만든 네이버 원본."""
    product_order: dict[str, Any] = {
        "productOrderId": item_no, "productName": "보기 붙박이장", "productOrderStatus": "PAYED",
        "totalPaymentAmount": amount,
        "shippingAddress": {"name": "홍길동", "tel1": phone, "baseAddress": "서울시 강남구 테헤란로 152"}}
    raw = {"order": {"orderId": order_no, "ordererName": "홍길동", "ordererTel": phone},
                "productOrder": product_order}
    if state:
        product_order.update(claimType=kind, claimStatus=state)
        raw[kind.lower()] = {"claimStatus": state}
    return raw


def link(owner: Order | None, order_no: str, item: int, state: str | None = None, *, mirror: bool = True,
          relation: str = "NEW", days: float = 1, **options: Any) -> ExternalOrderLink:
    """연결 줄 하나. ``mirror`` 가 꺼지면 옮겨 적은 칸을 비워 둔다."""
    raw = snapshot(state, order_no, f"P-{order_no}-{item}", **options)
    made = ExternalOrderLink(
        channel="NAVER", external_id=f"P-{order_no}-{item}", external_order_no=order_no,
        sync_status="LINKED" if owner is not None else "COLLECTED", raw_snapshot=raw,
        order_id=owner.id if owner is not None else None, group_key=group_key_text(raw),
        created_at=days_ago(days))
    if owner is not None:
        made.relation = relation
    if mirror:
        for name, value in claim_mirror_values(raw).items():
            setattr(made, name, value)
    db_session.add(made)
    db_session.flush()
    return made


def order(status: str = "RECEIVED", *, phone: str = PHONES[0], data: Any = None, trashed: bool = False,
           amount: int = 500000) -> Order:
    """우리 주문 하나."""
    made = Order(received_date="2026-09-01", customer_name="홍길동", phone=phone, erp_phone_digits=phone,
                  address="서울시 강남구 테헤란로 152", product="붙박이장", status=status, payment_amount=amount,
                  created_at=days_ago(5), structured_data=data)
    if trashed:
        made.status, made.original_status, made.deleted_at = "DELETED", status, "2026-09-05 10:00:00"
    db_session.add(made)
    db_session.flush()
    return made


def data(*, expected: Any = None, settled: Any = None, **more: Any) -> dict[str, Any]:
    """표시가 든 주문 문서."""
    made: dict[str, Any] = {"payments": {"deposit": 100000}, **more}
    if expected is not None:
        made[EXPECTED] = expected
    if settled is not None:
        made[SETTLED] = settled
    return made


def runner(name: str, calls: list[Callable[[Callable, Any], Any]]) -> tuple[Callable, Callable]:
    """부르는 꼴이 저마다 다른 함수를 한 번에 견주게 묶는다. 낸 오류도 답으로 담는다."""
    def make(function: Callable) -> Callable:
        def run(session: Any) -> list[Any]:
            answers = []
            for call in calls:
                try:
                    answers.append(copy.deepcopy(call(function, session)))
                except SQLAlchemyError:
                    raise  # 시험이 자료를 잘못 심은 것이다. 두 쪽이 같이 틀리면 견준 것이 없다.
                except Exception as error:  # noqa: BLE001 — 어떤 오류든 두 쪽이 같은지 견준다
                    answers.append([type(error).__name__, str(error)])
            return answers
        return run
    old, new = pair(name)
    return make(old), make(new)
