"""AS 화면의 검색과, 짚어서 온 주문 하나를 찾는 조회."""

from __future__ import annotations

from typing import Any

from sqlalchemy import String, cast, or_

from foms.areas.as_board.queries.expr import (
    _combined_as_content_expr,
    _display_address_expr,
    _display_customer_name_expr,
    _display_manager_name_expr,
    _display_phone_expr,
    _sql_compact,
)
from foms.areas.as_board.schemas.page_values import _compact_search_text
from models import Order


def _erp_order_search_filter(query, q, *, dialect_name='', use_postgres_regex=False):
    """고객명·전화·주소·내용 전체 검색 (공백 무시 + AS 내용 포함)."""
    compact_q = _compact_search_text(q)
    if not compact_q:
        return query
    term = f'%{compact_q}%'
    as_content = _combined_as_content_expr(
        dialect_name=dialect_name,
        use_postgres_regex=use_postgres_regex,
    )
    customer_name = _display_customer_name_expr(dialect_name=dialect_name)
    manager_name = _display_manager_name_expr(dialect_name=dialect_name)
    phone = _display_phone_expr(dialect_name=dialect_name)
    address = _display_address_expr(dialect_name=dialect_name)
    # 아래 여덟 줄에 perf-ok 를 단 까닭:
    #   이 OR 는 어떤 trgm 인덱스도 타지 않는다. `_sql_compact` 가 씌우는 `lower(regexp_replace(..))` 는
    #   표현식 인덱스(`ix_orders_*_trgm`)와 모양이 다르고, 한 줄만 인덱스를 못 타도 BitmapOr 가 되지 않는다.
    #   그래도 두는 것은 검색어를 넣었을 때만 돌고, 훑는 주문도 AS 가 있는 것뿐이기 때문이다.
    #   인덱스를 타게 하려면 여덟 칸을 합쳐 다듬은 생성 컬럼(+trgm/tsvector)이 있어야 한다.
    return query.filter(
        or_(
            _sql_compact(cast(Order.id, String), use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(customer_name, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(manager_name, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(phone, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(address, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(Order.product, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(Order.notes, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
            _sql_compact(as_content, use_postgres_regex=use_postgres_regex).ilike(term),  # perf-ok
        )
    )


def search_orders(base_query: Any, search_q: str, *, dialect_name: str) -> Any:
    """검색어로 좁힌 조회. DB 종류에 맞는 식을 쓴다."""
    return _erp_order_search_filter(
        base_query, search_q, dialect_name=dialect_name, use_postgres_regex=dialect_name == 'postgresql'
    )


def preview_search(base_query: Any, search_q: str, *, dialect_name: str) -> tuple[list[Order], list[Order]]:
    """(전체 검색에 걸린 주문, 고객명이 검색어와 똑같은 주문)을 두 건까지만 읽는다. 하나뿐인지만 알면 된다."""
    newest = Order.id.desc()
    found = search_orders(base_query, search_q, dialect_name=dialect_name).order_by(newest).limit(2).all()
    name = _sql_compact(
        _display_customer_name_expr(dialect_name=dialect_name), use_postgres_regex=dialect_name == 'postgresql'
    )
    named = base_query.filter(name == _compact_search_text(search_q)).order_by(newest).limit(2).all()
    return found, named


def pick_order(base_query: Any, order_id: int) -> Any:
    """``base_query`` 에서 주문 하나만 남긴 조회."""
    return base_query.filter(Order.id == order_id)
