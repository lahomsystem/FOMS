"""전체 내역을 찾는 말과 내 것만 보기로 거른다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.sql.elements import ColumnElement

from foms.areas.naver_desk.schemas.labels import HISTORY_FIND_MAX
from models import ExternalOrderLink, Order, OrderAssignment, OrderFreelancerLink


def _history_find_term(raw: Optional[str]) -> str:
    """찾는 말의 앞뒤 빈칸을 떼고 :data:`HISTORY_FIND_MAX` 글자까지만 남긴다. 없으면 빈 글자다."""
    return (raw or "").strip()[:HISTORY_FIND_MAX]


def _history_find_clause(term: str) -> Optional[ColumnElement]:
    """찾는 말로 연결 줄을 거르는 조건을 만든다.

    쪽을 나누기 전에 SQL 로 걸러야 모든 쪽에서 찾고 전체 수도 맞는다. 원본(JSONB)은 읽지 않고 칸만 본다:
    네이버 주문번호 · 받는 사람 이름 · 묶음 열쇠 · 연결된 주문의 손님 이름과 전화. 숫자가 들어 있으면 받는 사람과 주문한
    사람의 전화, 우리 주문번호도 본다. 제품 이름은 원본에만 있어 찾지 못한다.

    Args:
        term: :func:`_history_find_term` 이 다듬은 말.

    Returns:
        거르는 조건. 찾는 말이 없으면 ``None``.
    """
    if not term:
        return None

    pattern = f"%{term}%"
    digits = "".join(ch for ch in term if ch.isdigit())
    order_match = select(Order.id).where(
        or_(Order.customer_name.ilike(pattern), Order.phone.ilike(pattern)))
    clauses = [
        ExternalOrderLink.external_order_no.ilike(pattern),
        ExternalOrderLink.recipient_name.ilike(pattern),
        ExternalOrderLink.group_key.ilike(pattern),
        ExternalOrderLink.order_id.in_(order_match),  # perf-ok: orders 는 trgm 인덱스
    ]
    if digits:
        clauses.append(ExternalOrderLink.recipient_phone_digits.ilike(f"%{digits}%"))
        clauses.append(ExternalOrderLink.orderer_phone_digits.ilike(f"%{digits}%"))
        if len(digits) <= 9:
            # 화면에 보이는 우리 주문번호를 그대로 쳐도 찾는다.
            clauses.append(ExternalOrderLink.order_id == int(digits))
    return or_(*clauses)


def _history_mine_clause(user_id: int, *, is_freelancer: bool) -> ColumnElement[bool]:
    """내가 맡은 주문의 연결 줄만 남기는 조건. 주문이 아직 없는 줄은 걸리지 않는다.

    Args:
        user_id: 보는 사람의 id.
        is_freelancer: 프리랜서인지. 프리랜서는 프리랜서 연결 표로, 직원은 지금 영업 담당으로 내 주문을 정한다.
    """
    if is_freelancer:
        own = select(OrderFreelancerLink.order_id).where(
            OrderFreelancerLink.user_id == int(user_id))
        return ExternalOrderLink.order_id.in_(own)  # perf-ok: 연결 표 user_id 인덱스
    mine = select(OrderAssignment.order_id).where(
        OrderAssignment.active.is_(True),
        OrderAssignment.domain == "SALES",
        OrderAssignment.user_id == int(user_id),
    )
    return ExternalOrderLink.order_id.in_(mine)  # perf-ok: order_assignments 소형 표


def _apply_history_scope(query: Any, *, find: str = "",
                         mine_user_id: Optional[int] = None,
                         mine_is_freelancer: bool = False) -> Any:
    """찾는 말과 내 것만 보기를 조회에 건다. 목록과 단추 숫자가 모두 이 함수를 거쳐야 서로 맞는다.

    Args:
        query: 연결 줄을 읽는 조회.
        find: 찾는 말.
        mine_user_id: 내 것만 볼 때 그 사용자 id. 모두 볼 때는 ``None``.
        mine_is_freelancer: 그 사용자가 프리랜서인지.

    Returns:
        좁힌 조회.
    """
    find_clause = _history_find_clause(find)
    if find_clause is not None:
        query = query.filter(find_clause)
    if mine_user_id is not None:
        query = query.filter(_history_mine_clause(mine_user_id, is_freelancer=mine_is_freelancer))
    return query
