"""'내 것' 범위로 옮길 때 짧은 낱말 검색 칸 술어를 빼는지(검토 지적 1, 2026-12-19).

``literal_column("orders.erp_search_text…")`` 은 ``ClauseAdapter`` 가 별칭 ``orders_mine`` 으로 옮기지 못한다.
안쪽 UNION 에 그대로 들어가면 바깥 ``orders`` 를 보는 상관 서브쿼리가 되어 줄마다 다시 돈다
(로컬 4,000건, '내 것' 조건 21개, "김" 에서 40초 넘게). 범위에서만 빼고 바깥 조건으로는 남긴다.
"""

from __future__ import annotations

import pytest
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects import postgresql

from foms.persistence.main.models import Order
from foms.services import erp_search_text_column as column_mod
from foms.services.erp_permissions import mine_membership_clause


@pytest.fixture()
def _column_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(column_mod, "short_term_column_available", lambda: True)


def _sql(clause) -> str:
    return str(select(Order.id).where(clause).compile(dialect=postgresql.dialect()))


@pytest.mark.usefixtures("_column_on")
@pytest.mark.parametrize("contact", [False, True])
def test_search_column_never_lands_inside_the_mine_union(contact: bool) -> None:
    search = column_mod.erp_search_text_clause("%김%", customer_contact_only=contact)
    assert search is not None
    scope = and_(Order.is_erp_order.is_(True), or_(search, Order.id == 1), Order.id > 0)
    mine_conds = [Order.manager_name == "김", Order.id < 100]

    sql = _sql(mine_membership_clause(mine_conds, scope_conds=[scope]))

    union_part = sql[sql.index("UNION"):] if "UNION" in sql else sql
    assert "orders.erp_search_text" not in union_part
    # 옮길 수 있는 나머지 범위는 그대로 별칭으로 옮겨 좁힌다.
    assert "orders_mine.is_erp_order" in sql
    assert "orders_mine.id > " in sql


def test_adaptable_scope_conds_keeps_plain_conditions_and_skips_none() -> None:
    a, b = Order.is_erp_order.is_(True), Order.id > 0
    assert column_mod.adaptable_scope_conds([None, and_(a, and_(b))]) == [a, b]


@pytest.mark.usefixtures("_column_on")
def test_whole_scope_that_is_only_the_search_clause_drops_out() -> None:
    search = column_mod.erp_search_text_clause("%김%")
    assert column_mod.adaptable_scope_conds([search]) == []
