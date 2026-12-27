"""주문과 집에 묶인 네이버 연결 줄을 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from models import ExternalOrderLink


def snapshots_of_household(session: Session, *, channel: str, group_key: Optional[str],
                           external_order_no: Optional[str]) -> list[Any]:
    """한 집의 네이버 원본을 모두 읽는다.

    Args:
        session: DB 세션.
        channel: 판매 채널.
        group_key: 집 열쇠. 있으면 이것으로 모은다.
        external_order_no: 네이버 주문번호. 집 열쇠가 없을 때 쓴다.
    """
    same_household = (ExternalOrderLink.group_key == group_key if group_key
                      else ExternalOrderLink.external_order_no == external_order_no)
    rows = (session.query(ExternalOrderLink.raw_snapshot)
            .filter(ExternalOrderLink.channel == channel, same_household)
            .all())
    return [snapshot for (snapshot,) in rows]


def links_of_orders(session: Session, order_ids: list[int], *,
                    relations: Optional[tuple[str, ...]] = None) -> list[Row]:
    """주문들에 붙은 연결 줄에서 판단에 쓰는 칸만 읽는다.

    Args:
        session: DB 세션.
        order_ids: 우리 주문 번호 목록.
        relations: 이 관계의 줄만 읽는다. ``None`` 이면 가리지 않는다.
    """
    query = (session.query(ExternalOrderLink.order_id, ExternalOrderLink.raw_snapshot,
                           ExternalOrderLink.external_order_no, ExternalOrderLink.id,
                           ExternalOrderLink.external_id, ExternalOrderLink.triage_state,
                           ExternalOrderLink.created_at)
             .filter(ExternalOrderLink.order_id.in_(order_ids)))  # perf-ok: 부르는 쪽이 주문 수를 묶는다
    if relations:
        query = query.filter(ExternalOrderLink.relation.in_(relations))
    return query.all()


def repay_link_times(session: Session) -> list[Row]:
    """재결제로 붙은 모든 줄의 ``(주문 번호, 수집 시각)``."""
    return (session.query(ExternalOrderLink.order_id, ExternalOrderLink.created_at)
            .filter(ExternalOrderLink.relation == "REPAY",
                    ExternalOrderLink.order_id.isnot(None))
            .all())
