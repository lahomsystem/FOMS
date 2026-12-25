"""전체 내역을 찾는 말과 내 것만 보기로 거른다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import or_, select
from sqlalchemy.sql.elements import ColumnElement

from foms.areas.naver_desk.routes.viewer import _viewer_is_freelancer
from foms.areas.naver_desk.schemas.labels import HISTORY_FIND_MAX
from models import ExternalOrderLink, Order, OrderAssignment, OrderFreelancerLink


def _history_find_term(raw: Optional[str]) -> str:
    """이력 탭 찾기 낱말을 정리한다 — 빈 값이면 빈 문자열(필터 없음).

    Args:
        raw: 쿼리스트링에서 온 원문.

    Returns:
        앞뒤 공백을 떼고 :data:`HISTORY_FIND_MAX` 로 자른 낱말.
    """
    return (raw or "").strip()[:HISTORY_FIND_MAX]


def _history_find_clause(term: str) -> Optional[ColumnElement]:
    """이력 탭 찾기 술어 — **SQL 로** 좁힌다(집 선정 단계에서 쓴다).

    파이썬으로 거르지 않는 이유: 쪽을 먼저 자른 뒤에 걸러내면 ``total``·``pages`` 가
    거짓말이 되고(캡 뒤 파이썬 분류 함정), 무엇보다 찾기가 **지금 쪽 50집**에만 닿는다 —
    16쪽짜리 이력에서 사람이 이름을 쳐도 0주문이 나온 그 결함이다(2026-09-02 사용자 보고).

    보는 자리(모두 컬럼이다 — JSONB 스캔 금지):
      * ``external_order_no`` — 네이버 주문번호(행 어디에도 글자로 없어 여기서만 찾힌다).
      * ``recipient_name`` — 스냅샷 수취인 이름의 컬럼 사본(주문이 아직 없는 수집분).
      * ``group_key`` — 집 키(주문번호·수취인 전화·주소를 이은 값).
      * 붙은 FOMS 주문의 ``customer_name``·``phone`` — ``orders`` 는 이 두 칸에 인덱스가
        있다(``ix_orders_customer_name_trgm`` · ``phone`` b-tree).
      * 숫자만 친 경우: 수취인·주문자 전화 숫자, 그리고 FOMS 주문번호 정확일치.

    ``product`` 는 못 본다 — 제품명은 ``raw_snapshot`` 파생값이라 SQL 이 닿지 못한다.
    그래서 placeholder 도 제품을 약속하지 않는다(칸이 못 하는 일을 적으면 또 오해가 난다).

    Args:
        term: :func:`_history_find_term` 이 정리한 낱말(빈 문자열이면 ``None`` 을 준다).

    Returns:
        ``or_`` 술어 또는 ``None``.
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
            # 화면이 FOMS 주문을 `#5053` 으로 보여준다 — 그 숫자를 그대로 쳐도 찾혀야 한다.
            clauses.append(ExternalOrderLink.order_id == int(digits))
    return or_(*clauses)


def _history_mine_clause(user_id: int) -> ColumnElement[bool]:
    """'내 담당만' 술어 — 붙은 FOMS 주문의 **현재 영업 담당**이 이 사람인 링크(2026-10-28).

    담당의 정본은 ``order_assignments`` 의 active SALES 행이다(주문당 1명, partial unique).
    released 행은 옛 담당이라 빼고, 주문이 아직 없는 수집분은 담당도 없으니 안 걸린다.
    작은 표(운영 963행)라 ``IN (select)`` 하나로 끝난다 — JSONB 를 타지 않는다.

    Args:
        user_id: 현재 사용자 id.

    Returns:
        ``order_id IN (...)`` 술어.
    """

    if _viewer_is_freelancer():
        # 켜진 프리랜서의 "내 주문" 정본은 연결 표 하나다(freelancer_orders 모듈 docstring) —
        # 담당 배정 표가 아니다. 다른 화면(대시보드·이력)과 같은 모집단을 말하게 한다.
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
                         mine_user_id: Optional[int] = None) -> Any:
    """이력 탭의 범위 술어(찾기 낱말 · 내 담당만)를 쿼리에 건다 — 목록·칩 숫자 공용.

    목록만 좁히고 칩이 전체를 말하면 한 화면이 두 모집단을 주장한다. 그래서 다섯 조회
    (:func:`_link_rows` 와 칩 숫자 넷)가 이 한 곳을 거친다.

    Args:
        query: 링크 기준 SQLAlchemy 쿼리.
        find: 찾기 낱말(:func:`_history_find_clause`).
        mine_user_id: '내 담당만' 이 켜졌으면 그 사용자 id, 아니면 ``None``.

    Returns:
        좁힌 쿼리.
    """
    find_clause = _history_find_clause(find)
    if find_clause is not None:
        query = query.filter(find_clause)
    if mine_user_id is not None:
        query = query.filter(_history_mine_clause(mine_user_id))
    return query
