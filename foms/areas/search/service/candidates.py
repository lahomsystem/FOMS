"""검색어에 맞을 만한 주문 묶음을 고른다(보통 검색 · 초성 검색 · 지난 주문까지)."""

from __future__ import annotations

from sqlalchemy import and_
from sqlalchemy.orm import Session

from foms.areas.search.queries.orders import (
    _MAX_HISTORY_FALLBACK_ROWS,
    _active_orders,
    _order_id_prefilter,
    _phone_digit_prefilter,
    _term_prefilter,
    _unified_token_clause,
)
from foms.areas.search.schemas.terms import _compact, _search_tokens, _to_chosung, is_chosung_query
from foms.services.erp_display import _normalize_for_search
from models import Order

# 초성 검색은 이름 두 칸(컬럼 + structured_data 고객명)만 전 기간 훑는다. 맞는 주문이
# 이보다 많으면 최신순으로 자른다(분류·관련도 정렬 뒤 묶음마다 8건만 보이므로 넉넉하다).
_MAX_CHOSUNG_HITS = 500


def _base_orders_query(
    db: Session, query: str, scope=None
) -> tuple[list[Order], list[Order] | None]:
    """
    주문 번호 · 전화 · 보이는 칸으로 저마다 찾아 겹치는 것을 빼고 합친다.

    숫자 하나가 주문 번호일 수도 전화일 수도 있으므로, 한쪽에서 찾았다고 멈추지 않는다.

    Returns:
        ``(찾은 주문, 보이는 칸으로 찾은 ERP 주문)``. 뒤의 것은 `_history_style_orders_query` 가 같은 조건을
        다시 읽지 않게 넘겨준다. 초성 검색에서는 ``None`` 이다.
    """
    candidates: list[Order] = []
    seen: set[int] = set()

    def _extend(rows) -> None:
        for order in rows or []:
            oid = int(order.id)
            if oid in seen:
                continue
            seen.add(oid)
            candidates.append(order)

    _extend(_order_id_prefilter(db, query, scope))

    # 초성은 글자 그대로는 어디에도 들어 있지 않으므로 이름만 따로 훑는다.
    if is_chosung_query(query):
        ids = chosung_matching_order_ids(db, query, scope=scope)
        if ids:
            by_id = {
                int(order.id): order
                for order in _active_orders(db, scope).filter(Order.id.in_(ids)).all()
            }
            _extend([by_id[oid] for oid in ids if oid in by_id])
        return candidates, None

    _extend(_phone_digit_prefilter(db, query, scope))
    term_rows = _term_prefilter(db, query, scope)
    _extend(term_rows)
    return candidates, term_rows


def chosung_matching_order_ids(
    db: Session,
    query: str,
    *,
    scope=None,
    limit: int = _MAX_CHOSUNG_HITS,
) -> list[int]:
    """초성(ㅅㅈㄱ)이 고객 이름의 앞 글자들과 맞는 주문 번호. 최근 것부터이고 ERP 가 아닌 옛 주문도 든다.

    오래된 주문도 나오도록 모든 주문을 훑는다. 주문을 통째로 읽지 않고 이름 두 칸만 읽어 가볍다.
    """
    cq = _compact(query)
    if not cq:
        return []
    sd_name = Order.structured_data["parties"]["customer"]["name"].as_string()
    rows = (
        _active_orders(db, scope)
        .with_entities(Order.id, Order.customer_name, sd_name)
        .order_by(Order.id.desc())
        .all()
    )
    ids: list[int] = []
    for order_id, column_name, structured_name in rows:
        if any(
            name and _to_chosung(_compact(name)).startswith(cq)
            for name in (structured_name, column_name)
        ):
            ids.append(int(order_id))
            if len(ids) >= limit:
                break
    return ids


def _history_style_orders_query(
    db: Session,
    query: str,
    scope=None,
    erp_rows: list[Order] | None = None,
) -> list[Order]:
    """
    ERP 가 아닌 옛 주문까지 보이는 칸으로 찾는다. 옛 주문은 여기서만 걸린다.

    ``erp_rows`` 는 `_term_prefilter` 가 한도를 채우지 않고 끝까지 읽은 ERP 주문이다. 이것을 받으면
    ERP 가 아닌 주문만 읽어 합친다. 합친 차례는 DB 가 세우는 차례와 같다: ``created_at`` 과 ``id`` 가
    큰 것부터이고, ``created_at`` 이 빈 주문은 PostgreSQL 처럼 맨 앞이다.
    """
    trimmed = _normalize_for_search(query)
    if not trimmed or is_chosung_query(trimmed):
        return []
    tokens = _search_tokens(trimmed)
    if not tokens:
        return []

    q = _active_orders(db, scope).filter(and_(*[_unified_token_clause(tok) for tok in tokens]))
    if erp_rows is not None:
        q = q.filter(Order.is_erp_order.isnot(True))
    rows = (
        q.order_by(Order.created_at.desc(), Order.id.desc())
        .limit(_MAX_HISTORY_FALLBACK_ROWS)
        .all()
    )
    if erp_rows is None:
        return rows
    merged = sorted(
        [*erp_rows, *rows],
        key=lambda o: (o.created_at is None, o.created_at or 0, int(o.id)),
        reverse=True,
    )
    return merged[:_MAX_HISTORY_FALLBACK_ROWS]
