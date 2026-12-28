"""검색어에 걸릴 만한 주문을 DB 에서 추린다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_
from sqlalchemy.orm import Session

from foms.areas.search.schemas.terms import _is_four_digit_query, _search_tokens
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate, visible_order_search_clause
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.phone_search import extract_phone_digit_query
from models import Order

# 최근 주문부터 이만큼 읽는다. 너무 적으면 흔한 성씨를 찾을 때 오래된 주문이 빠진다.
_MAX_SQL_ROWS = 300
_MAX_HISTORY_FALLBACK_ROWS = 200


def construction_scope_user(user: Any) -> Any:
    """통합 검색을 자기 담당 주문으로 좁혀야 하는 사용자면 그 사용자, 아니면 None.

    시공팀은 다른 화면에서도 자기 담당만 본다(``erp_mine_only_for_construction``). 활동 중인 프리랜서는
    연결 표(``order_freelancer_links``)에 이어진 주문만 본다.
    """
    if user is None:
        return None
    if getattr(user, "team", None) == "CONSTRUCTION" or is_list_freelancer(user):
        return user
    return None


def _owner_scope(owner: Any):
    """``owner`` 가 맡은 주문만 고르는 조건. 고를 조건이 하나도 없으면 한 건도 나오지 않게 한다."""
    if owner is None:
        return None
    clause = mine_membership_clause(build_mine_sql_filter(owner))
    return clause if clause is not None else (Order.id == -1)


def _active_orders(db: Session, scope):
    """지우지 않은 주문. ``scope`` 가 있으면 그 조건까지 붙인다."""
    q = db.query(Order).filter(Order.active_filter())
    return q.filter(scope) if scope is not None else q


def _unified_token_clause(tok: str):
    """낱말 하나를 찾는 조건. 숫자 네 자리만 과거 이력 화면과 다르다.

    과거 이력은 네 자리를 전화 끝자리로만 찾는다. 통합 검색은 번호가 일부만 기억날 때도 찾을 수 있게
    가운데 자리까지 본다.
    """
    if _is_four_digit_query(tok):
        return erp_order_dashboard_search_predicate(f"%{tok}%", raw_query=tok)
    return visible_order_search_clause(tok)


def _order_id_prefilter(db: Session, query: str, scope=None):
    """
    숫자만 쳤으면(앞에 ``#`` 이 있어도 된다) 그 번호의 주문을 찾는다.
    """
    raw = (query or "").strip().lstrip("#").strip()
    if not raw.isdigit():
        return None
    try:
        order_id = int(raw)
    except ValueError:
        return None
    # 전화번호처럼 너무 큰 수는 주문 번호로 보지 않는다.
    if order_id <= 0 or order_id > 2_000_000_000:
        return None
    return (
        _active_orders(db, scope)
        .filter(Order.id == order_id)
        .limit(1)
        .all()
    )


def _phone_digit_prefilter(db: Session, query: str, scope=None):
    """전화번호로 보이는 숫자면 그 숫자가 든 ERP 주문을 최근 것부터 찾는다."""
    digits = extract_phone_digit_query(query)
    if not digits:
        return None
    q = _active_orders(db, scope).filter(Order.is_erp_order.is_(True))
    return (
        q.filter(Order.erp_phone_digits.isnot(None))
        .filter(Order.erp_phone_digits.contains(digits))
        .order_by(Order.id.desc())
        .limit(_MAX_SQL_ROWS)
        .all()
    )


def _term_prefilter(db: Session, query: str, scope=None):
    """
    화면에 보이는 칸에 모든 낱말이 든 ERP 주문. 낱말마다 다른 칸에 있어도 되고 차례는 따지지 않는다.
    """
    tokens = _search_tokens(query)
    if not tokens:
        return []
    q = _active_orders(db, scope).filter(Order.is_erp_order.is_(True))
    clauses = [_unified_token_clause(tok) for tok in tokens]
    return (
        q.filter(and_(*clauses))
        .order_by(Order.id.desc())
        .limit(_MAX_SQL_ROWS)
        .all()
    )
