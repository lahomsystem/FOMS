"""AS 화면의 주소를 나눈 작은 함수들이 옛 함수와 같은 답을 내는지 본다. 화면을 열어서는 닿기 어려운 값까지 넣는다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import ClassVar

import pytest
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Query

from foms.areas.as_board.queries import page_orders, page_search
from foms.areas.as_board.schemas import page_values
from foms.areas.as_board.service import page_move
from foms.web.cs import as_dashboard as old_page
from models import Order

DIALECTS = {"postgresql": postgresql.dialect(), "sqlite": sqlite.dialect()}
DOCUMENTS = [None, "", "{깨짐", {}, {"shipment": None}, {"shipment": {}}, {"shipment": {"sales_delivery": True}},
             {"shipment": {"sales_delivery": "true"}}, {"shipment": {"sales_delivery": 1}},
             '{"shipment": {"sales_delivery": true}}']


def _sql(query: Query, dialect: str) -> tuple[str, dict]:
    made = query.statement.compile(dialect=DIALECTS[dialect])
    return str(made), dict(made.params)


@pytest.mark.parametrize("text", [None, "", "  ", "영업 / 택배", "ABC  d\te", "\u1112\u1169\u11bc 길동", 19, 0])
def test_compact_text_same(text):
    """자모가 떨어진 글자는 붙이고, 빈칸은 없애고, 큰 글자는 작게."""
    assert page_values._compact_search_text(text) == old_page._compact_search_text(text)


@pytest.mark.parametrize("text", [None, "", "/", "영업택배", "영업/택배", "/영업//택배/", "영업택배2", "택배"])
def test_sales_delivery_word_same(text):
    assert page_move._is_sales_delivery_search(text) is old_page._is_sales_delivery_search(text)


@pytest.mark.parametrize("document", DOCUMENTS)
@pytest.mark.parametrize("status", ["AS_COMPLETED", "AS_RECEIVED", None])
@pytest.mark.parametrize("done", [None, "", "2026-12-10"])
def test_tab_of_order_same(document, status, done):
    """끝난 날이 있어야 완료 탭이다."""
    order = SimpleNamespace(structured_data=document, status=status, as_completed_date=done)
    assert page_move._order_is_sales_delivery(order) is old_page._order_is_sales_delivery(order)
    assert page_move._erp_as_tab_for_order(order) == old_page._erp_as_tab_for_order(order)


@pytest.mark.parametrize("dialect", list(DIALECTS))
@pytest.mark.parametrize("text", ["홍길동", " 부품이 모자 ", "19", "", "  "])
def test_search_same(dialect, text):
    """DB 종류마다 검색 식이 다르다. 빈 검색어는 거르지 않는다."""
    base = Query(Order)
    old = old_page._erp_order_search_filter(
        base, text, dialect_name=dialect, use_postgres_regex=dialect == "postgresql")
    new = page_search.search_orders(base, text, dialect_name=dialect)
    assert _sql(new, dialect) == _sql(old, dialect)
    assert (new is base) is (not text.strip())
    plain = page_search._erp_order_search_filter(base, text)
    assert _sql(plain, dialect) == _sql(old_page._erp_order_search_filter(base, text), dialect)


class _Written(Query):
    """DB 에 묻지 않고 물으려던 조회만 적어 둔다."""

    asked: ClassVar[list[Query]] = []

    def all(self):
        self.asked.append(self)
        return []


@pytest.mark.parametrize("dialect", list(DIALECTS))
def test_preview_same(dialect, monkeypatch):
    """한 사람만 걸리는 이름인지 볼 때 묻는 두 조회. 이름은 DB 종류에 맞는 식으로 견준다."""
    monkeypatch.setattr(_Written, "asked", [])
    base, regex, newest = _Written(Order), dialect == "postgresql", Order.id.desc()
    assert page_search.preview_search(base, " 홍 길동 ", dialect_name=dialect) == ([], [])
    name = old_page._sql_compact(
        old_page._display_customer_name_expr(dialect_name=dialect), use_postgres_regex=regex)
    old = [
        old_page._erp_order_search_filter(base, " 홍 길동 ", dialect_name=dialect, use_postgres_regex=regex),
        base.filter(name == "홍길동"),
    ]
    assert [_sql(query, dialect) for query in _Written.asked] == [
        _sql(query.order_by(newest).limit(2), dialect) for query in old]


@pytest.mark.parametrize(("asked", "orders", "shown"), [
    (1, 0, (1, 0)), (9, 0, (9, 0)), (0, 0, (1, 0)), (-3, 5, (1, 1)), (1, 100, (1, 1)), (2, 100, (1, 1)),
    (2, 101, (2, 2)), (3, 201, (3, 3)), (4, 201, (3, 3)),
])
def test_page_number(asked, orders, shown):
    """백 건마다 한 쪽. 한 건도 없으면 넘친 번호가 그대로 남는다."""
    assert page_values.fit_page(asked, orders) == shown


@pytest.mark.parametrize(("db", "name"), [
    (SimpleNamespace(), ""),
    (SimpleNamespace(get_bind=lambda: None), ""),
    (SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=None)), ""),
    (SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name=None))), ""),
    (SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="PostgreSQL"))), "postgresql"),
])
def test_dialect_name(db, name):
    assert page_orders.dialect_name_of(db) == name
