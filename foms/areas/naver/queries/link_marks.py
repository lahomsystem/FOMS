"""네이버 연결 줄을 잠그고 지금 적혀 있는 값을 새로 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import ExternalOrderLink, Order


def locked_marks(session: Session, link: ExternalOrderLink) -> dict[int, Any]:
    """같은 네이버 주문의 줄을 번호 차례로 한 번에 잠그고, 줄마다 적혀 있는 표시(``triage_state``)를 읽는다.

    보내는 일은 추가상품과 본품을 정해진 차례로 적고, 주문 만들기는 누른 줄부터 찾는다. 저마다의 차례대로 하나씩
    잠그면 서로 기다리다 한쪽이 실패하고, 네이버에는 이미 보낸 일의 표시가 사라진다. 잠금은 커밋할 때 풀린다.
    """
    lines = session.query(ExternalOrderLink.id, ExternalOrderLink.triage_state)
    if link.external_order_no:
        lines = lines.filter(
            ExternalOrderLink.channel == link.channel, ExternalOrderLink.external_order_no == link.external_order_no
        )
    else:
        lines = lines.filter(ExternalOrderLink.id == link.id)
    return {line_id: marks for line_id, marks in lines.order_by(ExternalOrderLink.id).with_for_update()}


def lock_links(session: Session, links: list[ExternalOrderLink]) -> None:
    """여러 줄을 번호 차례로 한 번에 잠그고 새로 읽는다. 아직 적지 않은 고침이 있는 줄에는 쓰지 않는다.

    알림이 주문을 가리키므로 주문을 먼저 잡는다. 결제를 붙이고 떼는 일도 주문을 잠근 뒤 연결 줄을 고치기 때문에,
    차례가 다르면 서로 기다리다 한쪽이 실패한다.
    """
    order_ids = sorted({int(link.order_id) for link in links if link.order_id})
    if order_ids:
        (
            session.query(Order.id)
            .filter(Order.id.in_(order_ids))
            .order_by(Order.id)
            .with_for_update(read=True, key_share=True)
            .all()
        )
    (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id.in_([int(link.id) for link in links]))
        .order_by(ExternalOrderLink.id)
        .populate_existing()
        .with_for_update()
        .all()
    )
