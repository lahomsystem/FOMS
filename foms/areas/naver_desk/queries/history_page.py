"""전체 내역 한 쪽에 실을 집과 그 연결 줄 · 주문을 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func

from foms.areas.naver_desk.queries.counts import (
    _dispatch_pending_clause,
    _linked_order_trashed_clause,
    _place_pending_clause,
    _relation_clause,
)
from foms.areas.naver_desk.queries.history_scope import _apply_history_scope
from foms.areas.naver_desk.schemas.labels import PAGE_SIZE, VALID_STATUSES
from models import ExternalOrderLink, Order


def _history_key_query(db: Any, key_col: Any, *, status: Optional[str], place_pending: bool,
                       dispatch_pending: bool, relation_filter: bool, find: str,
                       mine_user_id: Optional[int], mine_is_freelancer: bool) -> Any:
    """걸러 보기에 맞는 집을 집마다 한 줄로 고르는 query.

    걸러 보기는 모두 '그런 연결 줄이 하나라도 있는 집'을 고른다.
    """
    query = (
        db.query(key_col, func.max(ExternalOrderLink.created_at).label("last_at"))
        .filter(ExternalOrderLink.channel == "NAVER")
    )
    if status in VALID_STATUSES:
        query = query.filter(ExternalOrderLink.sync_status == status)
        if status == "LINKED":
            # 단추 숫자와 같은 조건이다. 휴지통에 간 주문의 집은 '주문 만듦'이 아니다.
            query = query.filter(~_linked_order_trashed_clause())
    if place_pending:
        query = query.filter(_place_pending_clause())
    if dispatch_pending:
        query = query.filter(_dispatch_pending_clause())
    if relation_filter:
        query = query.filter(_relation_clause())
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id,
                                 mine_is_freelancer=mine_is_freelancer)
    return query.group_by(key_col)


def _history_page_keys(db: Any, key_col: Any, *, page: int, **filters: Any) -> tuple[list, int]:
    """이 쪽에 실을 집의 묶음 키와 걸러 낸 집의 총수.

    쪽은 상품주문이 아니라 집으로 센다. 상품주문으로 자르면 쪽 끝에서 한 집의 일부만 보인다.
    """
    query = _history_key_query(db, key_col, **filters)
    total = query.count()
    page_keys = [
        row[0] for row in query.order_by(func.max(ExternalOrderLink.created_at).desc(),
                                         key_col.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
        .all()
    ]
    return (page_keys, total)


def _links_of_keys(db: Any, key_col: Any, page_keys: list) -> list[ExternalOrderLink]:
    """고른 집의 연결 줄 전부. 걸러 보기와 맞지 않는 줄도 함께 싣는다."""
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                key_col.in_(page_keys))  # perf-ok: 페이지 키 batch(최대 PAGE_SIZE)
        .order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc())
        .all()
    )


def _orders_of_links(db: Any, links: list[ExternalOrderLink]) -> dict[int, Order]:
    """연결 줄에 붙은 주문을 한 번에 읽어 id 로 찾게 만든다. 지운 주문도 담는다."""
    order_ids = [int(link.order_id) for link in links if link.order_id]
    if not order_ids:
        return {}
    return {order.id: order
            for order in db.query(Order).filter(Order.id.in_(order_ids)).all()}
