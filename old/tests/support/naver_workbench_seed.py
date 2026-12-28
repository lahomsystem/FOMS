"""네이버 작업대 시험이 함께 쓰는 수집 링크 심기."""

from __future__ import annotations

from typing import Any

from db import db_session
from models import ExternalOrderLink, Order


def workbench_snapshot(*, order_no: str, po_id: str, name: str, tel: str, addr: str,
                       detail: str = "101호", place: str = "NOT_YET",
                       claim: str | None = None, amount: int = 100000) -> dict[str, Any]:
    """네이버 상품주문 상세 1건(중첩 형태)."""
    product_order: dict[str, Any] = {
        "productOrderId": po_id,
        "productName": f"{name} 상품",
        "quantity": 1,
        "totalPaymentAmount": amount,
        "productOrderStatus": "PAYED",
        "placeOrderStatus": place,
        "shippingAddress": {"name": name, "tel1": tel,
                            "baseAddress": addr, "detailedAddress": detail},
    }
    if claim:
        product_order["claimStatus"] = claim
    return {"order": {"orderId": order_no, "ordererName": name}, "productOrder": product_order}


def workbench_link(db, *, external_id: str, order_no: str, name: str, tel: str, addr: str,
                   detail: str = "101호", status: str = "COLLECTED", place: str = "NOT_YET",
                   claim: str | None = None, reviewed_at=None,
                   triage_state: dict | None = None) -> ExternalOrderLink:
    """수집 링크 1건을 심는다."""
    row = ExternalOrderLink(
        channel="NAVER",
        external_id=external_id,
        external_order_no=order_no,
        sync_status=status,
        place_order_status=place,
        reviewed_at=reviewed_at,
        triage_state=triage_state,
        raw_snapshot=workbench_snapshot(order_no=order_no, po_id=external_id, name=name,
                                        tel=tel, addr=addr, detail=detail, place=place,
                                        claim=claim),
    )
    db.add(row)
    db.commit()
    return row


def linked_household(order: Order, snapshot: dict, *, order_no: str,
                     relation: str = "NEW") -> ExternalOrderLink:
    """주문에 묶인(LINKED) 수집 링크 하나 — 집 관계를 직접 찍는다."""
    link = ExternalOrderLink(
        channel="NAVER",
        external_id=snapshot["productOrder"]["productOrderId"],
        order_id=order.id,
        external_order_no=order_no,
        sync_status="LINKED",
        relation=relation,
        raw_snapshot=snapshot,
    )
    db_session.add(link)
    db_session.commit()
    return link
