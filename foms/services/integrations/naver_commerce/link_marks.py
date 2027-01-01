"""네이버 주문 줄의 표시(``triage_state``)를 고치기 전에 그 줄을 잠그고 새로 읽는다.

발송 · 취소 · 반품 표시와 수집이 읽어 온 클레임, 화면의 체크가 이 한 칸에 함께 들어 있고, 적을 때는 통째로 적는다.
그래서 네이버의 답을 기다리는 동안 다른 쪽이 적은 것을 지우지 않으려면, 답을 받은 뒤에 잠그고 다시 읽은 것 위에 적어야 한다.
"""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from models import ExternalOrderLink, Order


def lock_same_order(session: Session, link: ExternalOrderLink) -> dict[int, Any]:
    """같은 네이버 주문의 줄을 번호 차례로 한 번에 잠그고, 줄마다 지금 적혀 있는 표시를 읽는다.

    보내는 일은 추가상품과 본품을 정해진 차례로 적고, 주문 만들기는 누른 줄부터 찾는다. 저마다의 차례대로 하나씩
    잠그면 서로 기다리다 한쪽이 실패하고, 네이버에는 이미 보낸 일의 표시가 사라진다. 잠금은 커밋할 때 풀린다.

    Args:
        session: DB 세션.
        link: 그 주문의 아무 줄이나 하나.

    Returns:
        ``{줄 번호: 표시}``.
    """
    lines = session.query(ExternalOrderLink.id, ExternalOrderLink.triage_state)
    if link.external_order_no:
        lines = lines.filter(ExternalOrderLink.channel == link.channel,
                             ExternalOrderLink.external_order_no == link.external_order_no)
    else:
        lines = lines.filter(ExternalOrderLink.id == link.id)
    return {line_id: marks for line_id, marks in lines.order_by(ExternalOrderLink.id).with_for_update()}


def marks_to_change(link: ExternalOrderLink) -> dict[str, Any]:
    """줄을 잠그고 지금 적혀 있는 표시의 사본을 준다. 고친 사본은 부르는 쪽이 줄에 다시 적는다.

    같은 네이버 주문의 줄도 함께 잠근다. 잠금은 커밋할 때 풀리므로, 네이버에 물을 것이 남았으면 다 묻고 나서 부른다.
    이 거래에서 고치고 아직 데이터베이스에 적지 않은 표시가 있으면 손에 든 것이 가장 새것이다.

    Args:
        link: 표시를 고칠 네이버 주문 줄.

    Returns:
        표시의 사본. 적힌 것이 없으면 빈 dict.
    """
    row = inspect(link)
    if row.persistent and not row.attrs.triage_state.history.has_changes():
        marks = lock_same_order(row.session, link)[link.id]
    else:
        marks = link.triage_state
    return copy.deepcopy(marks) if isinstance(marks, dict) else {}


def lock_links(session: Session, links: list[ExternalOrderLink]) -> None:
    """여러 줄을 번호 차례로 한 번에 잠그고 새로 읽는다. 아직 적지 않은 고침이 있는 줄에는 쓰지 않는다.

    알림이 주문을 가리키므로 주문을 먼저 잡는다. 결제를 붙이고 떼는 일도 주문을 잠근 뒤 네이버 줄을 고치기 때문에,
    차례가 다르면 서로 기다리다 한쪽이 실패한다.

    Args:
        session: DB 세션. 커밋할 때 풀린다.
        links: 잠글 네이버 주문 줄.
    """
    order_ids = sorted({int(link.order_id) for link in links if link.order_id})
    if order_ids:
        (
            session.query(Order.id)
            .filter(Order.id.in_(order_ids))
            .order_by(Order.id)
            .with_for_update(read=True, key_share=True)
            .all()  # perf-ok: 바뀐 상품주문이 붙은 주문만
        )
    (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id.in_([int(link.id) for link in links]))
        .order_by(ExternalOrderLink.id)
        .populate_existing()
        .with_for_update()
        .all()  # perf-ok: 바뀐 상품주문 줄만
    )


__all__ = ["lock_links", "lock_same_order", "marks_to_change"]
