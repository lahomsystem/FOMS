"""네이버 연결 시험 씨앗 — 주문 · 링크 만들기와 발송 표식 얹기(복사본을 모았다)."""

from __future__ import annotations

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import ExternalOrderLink, Order


def make_naver_order(parties: dict) -> Order:
    """네이버 스마트스토어에서 온 ERP 주문 1건(`parties` 는 호출부가 정한다)."""
    order = Order(
        received_date="2026-08-14", customer_name="이수취", phone="010-3333-4444",
        address="서울 강남구 1 101호", product="붙박이장", status="RECEIVED",
        is_erp_order=True,
        structured_data={"source": "NAVER_SMARTSTORE", "parties": parties},
    )
    db_session.add(order)
    db_session.commit()
    return order


def link_naver_order(order: Order, snapshot: dict) -> ExternalOrderLink:
    """주문에 네이버 원본 `snapshot` 을 붙인 LINKED 링크를 만든다."""
    link = ExternalOrderLink(
        channel="NAVER",
        external_id=snapshot["productOrder"]["productOrderId"],
        order_id=order.id,
        external_order_no=snapshot["order"]["orderId"],
        sync_status="LINKED",
        raw_snapshot=snapshot,
    )
    db_session.add(link)
    db_session.commit()
    return link


def stamp_naver_dispatch(link: ExternalOrderLink) -> None:
    """네이버 원본 발송 기록(``delivery.sendDate``)을 얹는다 — 판매자센터 수동 발송분."""
    row = db_session.get(ExternalOrderLink, int(link.id))
    snapshot = dict(row.raw_snapshot or {})
    snapshot["delivery"] = {"deliveryMethod": "DIRECT_DELIVERY",
                            "sendDate": "2026-08-30T14:03:00.000+09:00"}
    row.raw_snapshot = snapshot
    flag_modified(row, "raw_snapshot")
    db_session.commit()


def mark_dispatched_at(link: ExternalOrderLink, stamp: str) -> None:
    """워커가 남기는 **우리 쪽** 발송 표식(UTC naive isoformat)을 `stamp` 로 써 넣는다."""
    row = db_session.get(ExternalOrderLink, int(link.id))
    state = dict(row.triage_state or {})
    state["fulfillment"] = dict(state.get("fulfillment") or {}, dispatched_at=stamp)
    row.triage_state = state
    flag_modified(row, "triage_state")
    db_session.commit()
