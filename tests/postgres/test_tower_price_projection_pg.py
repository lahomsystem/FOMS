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
import copy

from sqlalchemy import event, insert, select

import foms.services.orders.dashboard_control_tower as ct
from foms.services import settlement_source as ss
from models import Order, OrderScheduleDate
from tests.domains.tower_price_helpers import (
    DATE_SETS,
    MONTH,
    PUSH_VARIANTS,
    TOWER_SHAPES,
    assert_amount_reads_in_range,
    expected_amount_reads,
    old_construction_amount_parts,
    seed_tower_orders,
    seed_tower_outsiders,
)
from tests.support.whole_document_sql import (
    capture_reads,
    from_subquery_select_list,
    select_list,
    whole_document_refs,
)

# 금액 읽기 허용 목록 — (날짜, 주문 번호) 짝 · 주문별 시공일 · 얇은 문서 안쪽 원본.
PAIR_READ_COLUMNS = ["order_schedule_dates.date AS order_schedule_dates_date", "orders.id AS orders_id"]
DATES_READ_COLUMNS = ["DISTINCT order_schedule_dates.order_id AS order_schedule_dates_order_id",
                      "order_schedule_dates.date AS order_schedule_dates_date"]
THIN_INNER_COLUMNS = ["orders.id AS id", "orders.structured_data #> '{}'::text[] AS sd"]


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
    # 허용 목록 — 금액 읽기 셋은 정해 둔 칸만 싣는다. 이름을 바꾸든 함수 · 바인드로 감싸든
    # 칸을 하나라도 더 실으면 여기서 깨진다(얇은 문서 원본 ``#> '{}' AS sd`` 는 하위 질의 안에서만 쓴다).
    assert [select_list(sql) for sql in others if sql is not thin[0]] == [PAIR_READ_COLUMNS, DATES_READ_COLUMNS]
    assert_thin_document_read(thin[0])


def assert_thin_document_read(sql):
    """얇은 문서 읽기 허용 목록 — 바깥은 번호 · 얇은 문서 두 칸, 안쪽 하위 질의는 번호 · 원본 두 칸뿐이다."""
    outer = select_list(sql)
    assert len(outer) == 2 and outer[0] == "settle_src.id" and outer[1].endswith(" AS structured_data"), outer
    assert from_subquery_select_list(sql) == THIN_INNER_COLUMNS
    assert sql.count("#> '{}'") == 1 and "OFFSET" in sql.upper()


def _seed_many_orders(session, count):
    """주문 ``count`` 건(표본 문서를 돌려 가며)과 이달 시공일 줄을 한 번에 넣는다(운영 한 달 333건보다 많게)."""
    shapes = [sd for sd in TOWER_SHAPES.values() if isinstance(sd, dict)]
    pushes = list(PUSH_VARIANTS.values())
    values = []
    for i in range(count):
        doc = copy.deepcopy(shapes[i % len(shapes)])
        doc.update(copy.deepcopy(pushes[i % len(pushes)]))
        doc["memo_long"] = "긴 메모 " * 200  # 금액과 상관없는 무거운 가지 — 얇은 문서에 실리면 안 된다
        values.append({"received_date": "2026-11-01", "customer_name": f"TWR-many-{i}", "phone": "010-0000-0000",
                       "address": "서울", "product": "붙박이장", "status": "PRODUCTION",
                       "erp_stage_code": "PRODUCTION", "is_erp_order": True, "structured_data": doc})
    ids = list(session.scalars(insert(Order).returning(Order.id), values))
    session.execute(insert(OrderScheduleDate), [
        {"order_id": oid, "kind": "construction", "date": MONTH[i % len(MONTH)], "source": "beta_schedule"}
        for i, oid in enumerate(ids)])
    session.flush()
    return ids


def test_many_orders_still_read_thin_documents_once(sql_projection):
    """주문이 수백 건(400)이어도 얇은 문서 읽기 한 번 — 많을 때만 통째로 읽고 파이썬에서 깎는 길을 막는다.

    받은 문서는 파이썬 정본과 같고, 무거운 가지(``memo_long``)는 DB 가 돌려준 값 어디에도 없다.
    """
    session = sql_projection
    ids = _seed_many_orders(session, 400)
    outsiders = seed_tower_outsiders(session)  # 같은 표에 든 범위 밖 주문 — 읽는 줄에 한 건도 섞이면 안 된다
    assert sum(len(v) for v in outsiders.values()) == 9
    base = ct._tower_base_query(session, None)
    full = dict(session.execute(select(Order.id, Order.structured_data).where(Order.id.in_(ids))).all())
    docs, reads = capture_reads(session.get_bind(), lambda: ct._thin_price_documents(base, ids))
    assert len(reads) == 1, [r.sql[:120] for r in reads]
    assert_thin_document_read(reads[0].sql)
    assert reads[0].names == ["id", "structured_data"] and len(reads[0].rows) == 400
    for oid, doc in reads[0].rows:
        assert doc == ss.project_settlement_sd(full[oid], ct.TOWER_PRICE_SD_SPEC), oid
        assert "memo_long" not in json.dumps(doc, ensure_ascii=False)
    assert docs == dict(reads[0].rows)
    # 금액 함수 자체도 400건에서 같은 길로 읽는다 — 함수가 부른 읽기를 모두 잡아 허용 목록으로 본다.
    month, amount_reads = capture_reads(session.get_bind(), lambda: ct._construction_amount_parts(base, MONTH))
    assert month[1] > 0 and month == old_construction_amount_parts(base, MONTH)
    assert_amount_reads_allowed(amount_reads, thin_ids=sorted(ids))
    pairs, thin_ids, dates = expected_amount_reads(session, ids, MONTH)
    assert len(pairs) == 400 and thin_ids == sorted(ids)
    assert_amount_reads_in_range(amount_reads, pairs, thin_ids, dates)
    # 얇은 문서 읽기를 번호 일부로 부르면 그 번호만 받는다(표에는 밖 주문이 더 있다).
    part = sorted(ids)[:37]
    got, part_reads = capture_reads(session.get_bind(), lambda: ct._thin_price_documents(base, part))
    assert sorted(got) == part and sorted(r[0] for r in part_reads[0].rows) == part


def assert_amount_reads_allowed(reads, *, thin_ids):
    """금액 함수가 낸 읽기 넷이 허용 목록 그대로다 — 짝 · 얇은 문서 · 시공일 · 희망 시공일.

    얇은 문서 읽기는 한 번이고 ``thin_ids`` 주문을 모두 얇게 받는다. 문서를 통째로 싣는 읽기는
    희망 시공일 읽기(바꾸지 않은 길) 하나뿐이고, 이 표본에서는 한 줄도 받아 오지 않는다.
    """
    assert len(reads) == 4, [r.sql[:120] for r in reads]
    pair, thin, dates, wish = reads
    assert select_list(pair.sql) == PAIR_READ_COLUMNS
    assert_thin_document_read(thin.sql)
    assert thin.names == ["id", "structured_data"] and sorted(r[0] for r in thin.rows) == thin_ids
    assert all("memo_long" not in json.dumps(doc, ensure_ascii=False) for _oid, doc in thin.rows)
    assert select_list(dates.sql) == DATES_READ_COLUMNS
    assert whole_document_refs(wish.sql) and wish.rows == []


def test_thin_price_documents_are_exactly_the_projection(sql_projection):
    """금액 함수가 받는 얇은 문서(``_thin_price_documents``) == 파이썬 정본 — 통째 문서가 새어 들지 않는다."""
    session = sql_projection
    ids = seed_tower_orders(session)
    full = dict(session.execute(select(Order.id, Order.structured_data).where(Order.id.in_(ids))).all())
    thin, reads = capture_reads(session.get_bind(),
                                lambda: ct._thin_price_documents(ct._tower_base_query(session, None), ids))
    assert len(reads) == 1 and reads[0].names == ["id", "structured_data"], [r.names for r in reads]
    assert_thin_document_read(reads[0].sql)
    assert dict(reads[0].rows) == thin
    assert set(thin) == set(ids)
    for oid, doc in thin.items():
        assert doc == ss.project_settlement_sd(full[oid], ct.TOWER_PRICE_SD_SPEC), oid


def test_reads_stay_inside_the_dates_and_orders_asked_for_pg(sql_projection):
    """범위 밖 주문을 함께 심어도 PostgreSQL 에서 읽은 줄 · 주문 번호가 읽어야 하는 것 그대로다.

    SQLite 쪽(``test_tower_price_projection.py``)과 같은 맞대기를 진짜 SQL 로 한 번 더 한다 — 짝 읽기 ·
    얇은 문서 읽기 · 시공일 읽기가 받아 온 줄을 시험 쪽에서 따로 센 값과 비교한다.
    """
    session = sql_projection
    ids = seed_tower_orders(session)
    seed_tower_outsiders(session)
    base = ct._tower_base_query(session, None)
    for label, dates in DATE_SETS.items():
        pairs, thin_ids, month_dates = expected_amount_reads(session, ids, dates)
        got, reads = capture_reads(session.get_bind(), lambda: ct._construction_amount_parts(base, dates))
        assert got == old_construction_amount_parts(base, dates), label
        assert_amount_reads_in_range(reads, pairs, thin_ids, month_dates)
    subset = sorted(ids)[:5]
    assert set(ct._thin_price_documents(base, subset)) == set(subset)
    assert set(ct._construction_dates_of(base, [subset[0]])) == {subset[0]}
