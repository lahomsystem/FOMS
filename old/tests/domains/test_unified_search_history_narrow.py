"""통합 검색 이력 폴백 좁히기(다-1): 옛 방식(전체 재조회)과 새 방식(ERP 아닌 주문만 조회)이 같은 결과를 낸다."""

from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import event

_WORD = "좁힘시험"


def _add_orders(db_session, specs):
    """specs: (is_erp, created_at) 목록. 이름에 검색어를 넣어 모두 맞게 한다."""
    from models import Order

    orders = []
    for idx, (is_erp, created_at) in enumerate(specs):
        order = Order(
            received_date="2026-01-01",
            customer_name=f"{_WORD}{idx}",
            phone=f"010-0000-{idx:04d}",
            address="Seoul",
            product="장",
            status="RECEIVED",
            is_erp_order=is_erp,
            created_at=created_at,
        )
        db_session.add(order)
        orders.append(order)
    db_session.commit()
    return orders


def _old_and_new(db_session, query=_WORD):
    from tests.support import search_paths as mod

    old = mod._history_style_orders_query(db_session, query)
    _, term_rows = mod._base_orders_query(db_session, query)
    new = mod._history_style_orders_query(db_session, query, erp_rows=term_rows)
    return [o.id for o in old], [o.id for o in new]


def test_narrow_same_order_with_mixed_erp_and_same_created_at(app, monkeypatch) -> None:
    """ERP 와 비 ERP 가 섞이고 created_at 이 같은 주문이 있어도 순서 · 자르는 자리가 같다."""
    from db import db_session
    from tests.support import search_paths as mod

    monkeypatch.setattr(*mod.patch_target("_MAX_HISTORY_FALLBACK_ROWS"), 7)
    base = dt.datetime(2026, 3, 1, 9, 0, 0)
    with app.app_context():
        specs = [
            (bool(i % 2), base + dt.timedelta(days=i // 3))  # 세 건씩 같은 created_at
            for i in range(20)
        ]
        _add_orders(db_session, specs)
        old, new = _old_and_new(db_session)
        assert len(old) == 7
        assert new == old


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_collect_hits_same_around_term_prefilter_limit(app, monkeypatch, delta) -> None:
    """1차 상한 직전 · 정확히 상한 · 상한 초과에서 묶음 결과가 옛 방식과 같다."""
    from db import db_session
    from tests.support import search_paths as mod

    limit = 6
    monkeypatch.setattr(*mod.patch_target("_MAX_SQL_ROWS"), limit)
    monkeypatch.setattr(*mod.patch_target("_MAX_SQL_ROWS_in_prefilter"), limit)
    monkeypatch.setattr(*mod.patch_target("_MAX_HISTORY_FALLBACK_ROWS"), 5)
    base = dt.datetime(2026, 3, 1, 9, 0, 0)
    with app.app_context():
        erp_count = limit + delta
        specs = [(True, base + dt.timedelta(hours=i // 2)) for i in range(erp_count)]
        specs += [(False, base + dt.timedelta(hours=i // 2)) for i in range(6)]
        _add_orders(db_session, specs)

        new = mod._collect_search_hits(db_session, _WORD, limit_per_group=50)
        real = mod._history_style_orders_query
        monkeypatch.setattr(
            *mod.patch_target("_history_style_orders_query"), lambda db, q, scope=None, erp_rows=None: real(db, q, scope)
        )
        old = mod._collect_search_hits(db_session, _WORD, limit_per_group=50)
        assert new == old


def test_second_query_reads_only_non_erp_when_first_query_not_full(app) -> None:
    """1차가 상한을 못 채우면 이력 폴백 쿼리는 ERP 아닌 주문만 읽는다."""
    from db import db_session
    from tests.support import search_paths as mod

    with app.app_context():
        _add_orders(db_session, [(True, None), (False, None)])
        statements: list[str] = []

        def _record(conn, cursor, statement, *args):
            statements.append(statement)

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", _record)
        try:
            mod._collect_search_hits(db_session, _WORD, limit_per_group=8)
        finally:
            event.remove(engine, "before_cursor_execute", _record)
        history = [s for s in statements if "ORDER BY orders.created_at DESC" in s]
        assert len(history) == 1
        assert "is_erp_order IS NOT" in history[0]
