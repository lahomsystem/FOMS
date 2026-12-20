"""모바일 홈 달력 시공 금액 — 진짜 SQL 이 만든 얇은 문서가 파이썬이 만든 것과 같다는 증명 (PGTEST-00 lane).

SQLite 레인(``tests/domains/test_tower_price_projection.py``)은 얇은 문서를 파이썬 정본으로 만든다.
진짜 SQL(``JSON_OBJECT … ABSENT ON NULL`` + 품목 원소 ``json_agg``)이 그 정본과 같은 문서를 내는지,
나간 SQL 에 ``structured_data`` 본문이 통째로 실리지 않는지는 여기서만 잴 수 있다.

1. 표본마다 SQL 얇은 문서 == 파이썬 정본(``json.dumps`` 글자까지).
2. 진짜 SQL 길의 네 반환값 == 옛 길(문서 통째).
3. 금액 읽기가 낸 SQL 에 문서 본문 칸이 없다(희망 시공일 읽기만 예외 — 바꾸지 않은 길) · 쿼리 4번.

``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import event, select

import foms.services.orders.dashboard_control_tower as ct
from foms.services import settlement_source as ss
from models import Order
from tests.domains.tower_price_helpers import (
    DATE_SETS,
    old_construction_amount_parts,
    seed_tower_orders,
)
from tests.support.whole_document_sql import whole_document_refs


@pytest.fixture
def sql_projection(pg_session):
    """SQL 투영이 실제로 걸리는 서버인지 확인한다(PostgreSQL 16+)."""
    if not ss.supports_sql_projection(pg_session):
        pytest.skip("PostgreSQL 16 미만 — JSON_OBJECT ABSENT ON NULL 이 없어 파이썬 투영으로 떨어진다")
    return pg_session


def test_sql_thin_document_equals_the_python_reference(sql_projection):
    """표본 × 보냄 표시마다 SQL 얇은 문서 == 파이썬 정본 — 값 · 없는 칸 · 원소 수 · 키 순서까지."""
    session = sql_projection
    ids = seed_tower_orders(session)
    # 통째 원본은 DB 에서 다시 읽는다(파이썬 dict 는 jsonb 왕복 전 키 순서라 기준이 못 된다).
    full = dict(session.execute(select(Order.id, Order.structured_data).where(Order.id.in_(ids))).all())
    rows = ss.fetch_settlement_rows(session, (Order.id,), (Order.id.in_(ids),),
                                    spec=ct.TOWER_PRICE_SD_SPEC)
    assert len(rows) == len(ids)
    for row in rows:
        expected = ss.project_settlement_sd(full[row.id], ct.TOWER_PRICE_SD_SPEC)
        assert row.structured_data == expected, row.id
        assert (json.dumps(row.structured_data, ensure_ascii=False)
                == json.dumps(expected, ensure_ascii=False)), f"{row.id}: 키 순서"


def test_sql_path_four_values_equal_the_old_path(sql_projection):
    """진짜 SQL 얇은 문서로 낸 네 반환값 == 옛 길(문서 통째)."""
    session = sql_projection
    seed_tower_orders(session)
    base = ct._tower_base_query(session, None)
    month = ct._construction_amount_parts(base, DATE_SETS["한 달"])
    assert month[1] > 0 and month[2] and month[3] > 0, "빈 결과끼리 같다는 거짓 통과"
    for label, dates in DATE_SETS.items():
        assert ct._construction_amount_parts(base, dates) == old_construction_amount_parts(base, dates), label


def test_amount_reads_never_select_the_document_body(sql_projection, pg_engine):
    """금액 읽기의 SQL 에 문서 본문 칸이 없고, 쿼리는 4번(짝 · 얇은 문서 · 시공일 · 희망 시공일)이다."""
    session = sql_projection
    seed_tower_orders(session)
    base = ct._tower_base_query(session, None)
    seen: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(pg_engine, "before_cursor_execute", _record)
    try:
        ct._construction_amount_parts(base, DATE_SETS["한 달"])
    finally:
        event.remove(pg_engine, "before_cursor_execute", _record)

    assert len(seen) == 4, seen
    # 희망 시공일 읽기(바꾸지 않은 길 — 운영 11건)는 희망일 칸을 읽으려고 문서를 싣는다.
    # 마지막 쿼리가 그 읽기다(앞의 셋이 금액 읽기).
    wish_sql, others = seen[-1], seen[:-1]
    assert whole_document_refs(wish_sql), "희망 시공일 읽기는 바꾸지 않았으니 문서를 싣는다"
    assert len(others) == 3
    thin = [sql for sql in seen if "JSON_OBJECT(" in sql]
    assert len(thin) == 1 and thin[0] in others, "얇은 문서 읽기는 한 번"
    assert thin[0].count("#> '{}'") == 1 and "OFFSET" in thin[0].upper()
    # 통째 문서가 들어가는 자리는 얇은 문서의 안쪽 원본(``#> '{}' AS sd``) 하나뿐이다. 이름을 바꾸거나
    # 함수로 감싸(``coalesce(orders.structured_data, …) AS full``) 한 칸 더 실어도 여기서 깨진다.
    refs = [ref for sql in others for ref in whole_document_refs(sql)]
    assert len(refs) == 1 and "#> '{}'" in refs[0] and refs[0] in thin[0], refs


def test_thin_price_documents_are_exactly_the_projection(sql_projection):
    """금액 함수가 받는 얇은 문서(``_thin_price_documents``) == 파이썬 정본 — 통째 문서가 새어 들지 않는다."""
    session = sql_projection
    ids = seed_tower_orders(session)
    full = dict(session.execute(select(Order.id, Order.structured_data).where(Order.id.in_(ids))).all())
    thin = ct._thin_price_documents(ct._tower_base_query(session, None), ids)
    assert set(thin) == set(ids)
    for oid, doc in thin.items():
        assert doc == ss.project_settlement_sd(full[oid], ct.TOWER_PRICE_SD_SPEC), oid
