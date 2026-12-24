"""SEARCHTEXT-00 실 PostgreSQL 계약: 검색용 칸(``erp_search_text`` · ``_contact``) 길과 옛 길이 같은 주문을 낸다.

설계 정본 ``docs/specs/2026-12-19-short-term-search_SPEC.md`` (나). 이 스위트가 고정하는 것:

1. 한 글자 · 두 글자 · 한글 · 숫자 · 영문 · 전화 뒷자리 낱말에서 옛 조건(가지 19개 · 고객 연락처 가지)과 새 조건(칸 하나)이
   같은 주문 번호를 낸다 — ERP 와 비 ERP, 협력사 주문, NULL 칸이 섞인 자료에서.
2. 주문을 고치면 칸이 따라 바뀐다(트리거가 채운다) — ORM 으로 넣고 고쳐도 PG 오류가 없다.
3. 칸이 없거나 · 트리거가 꺼졌거나 · 아직 덜 채워졌으면 옛 길로 가고, ORM 으로 주문을 읽고 써도 죽지 않는다.
4. 나눠 채우기 도구(``tools/ops/backfill_erp_search_text.py``)가 묶음으로 다 채우고, 두 번 겹쳐 돌지 않는다.
5. 칸 확인은 프로세스마다 한 번(요청마다 쿼리가 늘지 않는다). ``%`` · ``_`` · 줄바꿈 낱말, 세 글자 이상은 옛 길.

스키마는 ``models`` 의 ``create_all``(칸 없음) 위에 주문을 넣고, 마이그레이션 ``searchtext_00`` 의 DDL(빈 칸 ·
트리거)을 얹은 뒤 나눠 채우기로 채운다 — 운영에서 일어나는 순서 그대로다.
``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""

from __future__ import annotations

import uuid
from typing import Any, Iterator

import pytest
from sqlalchemy import create_engine, event, insert, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import URL
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from foms.services import erp_search_text_column as column_mod
from foms.services.db_url_resolver import PG_SQLALCHEMY_DRIVER
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from models import Order, PartnerOrg
from tests.postgres.conftest import _raw_connect, assert_test_db_name
from tests.support.search_index_contract import load_migration
from tools.ops import backfill_erp_search_text as backfill

mig = load_migration("searchtext_00_orders_erp_search_text.py")


def _upgrade(conn) -> None:  # noqa: ANN001
    """마이그레이션 upgrade 와 같은 DDL(빈 칸 · 함수 · 트리거)."""
    for sql in (mig.add_columns_sql(), mig.create_function_sql(), mig.drop_trigger_sql(), mig.create_trigger_sql()):
        conn.execute(text(sql))


def _downgrade(conn) -> None:  # noqa: ANN001
    conn.execute(text(mig.drop_trigger_sql()))
    conn.execute(text(f"DROP FUNCTION IF EXISTS {mig.FUNCTION}()"))
    conn.execute(text(mig.drop_columns_sql()))

TERMS = [
    "김", "민", "김민", "윤지", "한채", "박", "1", "0", "01", "5", "12", "67", "a", "A", "ab", "k",
    "동", "-", "3-", "x", "ㅇ", "서", "로", "이", "서울", "5678", "김민준",
]


def _sd(i: int) -> dict[str, Any]:
    parties: dict[str, Any] = {
        "customer": {"name": f"고객{i}", "phone": f"010-{1000 + i}-{5678 if i % 5 == 0 else 2000 + i}"},
        "manager": {"name": "박담당" if i % 4 == 0 else f"mgr{i}"},
        "orderer": {"name": f"서발주{i}" if i % 3 == 0 else "오더러"},
    }
    if i % 7 == 0:
        parties["buyer"] = {"name": f"김구매{i}", "phone": f"010-77{i:02d}-1111"}
    return {
        "parties": parties,
        "site": {"address_full": f"서울 로{i} 길 full" if i % 2 else "부산 해운대", "address_main": f"로{i}"},
        "items": [{"product_name": f"한채붙박이{i}" if i % 9 == 0 else f"p{i}", "name": f"item{i}"}],
        "schedule": {
            "measurement": {"date": "2026-09-01", "time": "10:30"},
            "construction": {"date": "2026-10-0%d" % (i % 9 + 1)},
        },
    }


def _row(i: int, partner_id: int | None) -> dict[str, Any]:
    is_erp = i % 4 != 0
    names = ["김민수", "이민준", "박지윤", "윤지호", "Kim Min", "ab", "x"]
    return {
        "received_date": "2026-09-01",
        "customer_name": names[i % len(names)],
        "phone": f"010-{1000 + i % 9000:04d}-{2000 + i % 3000:04d}",
        "address": "서울시 동작구 3-2" if i % 3 == 0 else f"경기 {i}",
        "product": "붙박이장" if i % 5 else "ㅇㅇ",
        "manager_name": None if i % 6 == 0 else f"담당{i % 5}",
        "status": "RECEIVED",
        "is_erp_order": is_erp,
        "partner_org_id": partner_id if i % 8 == 0 else None,
        "structured_data": _sd(i) if (is_erp or i % 8 == 0) else None,
    }


@pytest.fixture(scope="module")
def pg_url(pg_admin_url: URL) -> Iterator[URL]:
    """이 스위트 전용 throwaway DB."""
    db_name = assert_test_db_name(f"foms_test_searchtext_{uuid.uuid4().hex[:12]}")
    admin_dbname = pg_admin_url.database or "postgres"
    conn = _raw_connect(pg_admin_url, admin_dbname)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        conn.close()
    try:
        yield pg_admin_url.set(drivername=f"postgresql+{PG_SQLALCHEMY_DRIVER}", database=db_name)
    finally:
        assert_test_db_name(db_name)
        conn = _raw_connect(pg_admin_url, admin_dbname)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    (db_name,),
                )
                cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
        finally:
            conn.close()


@pytest.fixture(scope="module")
def pg_engine(pg_url: URL) -> Iterator[Engine]:
    """orders create_all(칸 없음) + 합성 자료 + 마이그레이션 DDL(빈 칸 · 트리거) + 나눠 채우기."""
    import app  # noqa: F401  (모델 모듈 등록)
    from db import Base

    engine = create_engine(pg_url, connect_args={"client_encoding": "utf8"}, poolclass=NullPool)
    Base.metadata.create_all(bind=engine)  # 주문 저장 훅이 읽는 다른 표도 필요하다
    with engine.begin() as conn:
        partner_id = conn.execute(
            insert(PartnerOrg.__table__).values(name="협력사A").returning(PartnerOrg.__table__.c.id)
        ).scalar_one()
        conn.execute(insert(Order.__table__), [_row(i, partner_id) for i in range(1, 241)])
        _upgrade(conn)
    summary = backfill.run(engine, apply=True, batch=100, pause=0)
    assert summary["filled"] == 240 and summary["remaining"] == 0, summary
    with engine.begin() as conn:
        conn.execute(text("ANALYZE orders"))
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def _probe(pg_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """칸 확인이 이 스위트의 DB 를 보게 하고, 환경변수는 켜 둔다."""
    monkeypatch.delenv(column_mod.ENV_FLAG, raising=False)
    column_mod.set_probe_engine(pg_engine)
    try:
        yield
    finally:
        column_mod.set_probe_engine(None)


def _ids(engine: Engine, term: str, *, contact: bool) -> set[int]:
    pred = erp_order_dashboard_search_predicate(f"%{term}%", customer_contact_only=contact, raw_query=term)
    with Session(engine) as session:
        return set(session.execute(select(Order.id).where(pred)).scalars())


def _sql(term: str, *, contact: bool = False) -> str:
    pred = erp_order_dashboard_search_predicate(f"%{term}%", customer_contact_only=contact, raw_query=term)
    return str(select(Order.id).where(pred).compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def _old_ids(engine: Engine, term: str, *, contact: bool, monkeypatch: pytest.MonkeyPatch) -> set[int]:
    monkeypatch.setenv(column_mod.ENV_FLAG, "0")
    try:
        return _ids(engine, term, contact=contact)
    finally:
        monkeypatch.delenv(column_mod.ENV_FLAG)


@pytest.mark.parametrize("contact", [False, True], ids=["전체", "고객연락처"])
def test_new_path_returns_the_same_order_ids_as_the_old_branches(
    pg_engine: Engine, contact: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """한두 글자 · 한글 · 숫자 · 전화 뒷자리 · ERP/비 ERP/협력사가 섞인 자료에서 주문 번호 집합이 같다."""
    nonempty = 0
    for term in TERMS:
        old = _old_ids(pg_engine, term, contact=contact, monkeypatch=monkeypatch)
        new = _ids(pg_engine, term, contact=contact)
        assert new == old, f"{term!r}: 옛 {len(old)}건 / 새 {len(new)}건, 차이 {sorted(new ^ old)[:10]}"
        if len(term) <= 2:
            assert "erp_search_text" in _sql(term, contact=contact), f"{term!r} 이 새 길을 타지 않았다"
        nonempty += bool(old)
    assert nonempty >= 12, "비교한 낱말이 대부분 0건이다 — 자료가 대조에 쓸모없다"


def test_contact_column_keeps_partner_orderer_name(pg_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    """협력사 주문의 주문자 이름(``서발주…``)은 고객 연락처 검색에서도 찾아진다 — 옛 조건과 같다."""
    old = _old_ids(pg_engine, "서발", contact=True, monkeypatch=monkeypatch)
    assert old, "협력사 주문자 이름으로 맞는 주문이 자료에 있어야 한다"
    assert _ids(pg_engine, "서발", contact=True) == old
    short_old = _old_ids(pg_engine, "발", contact=True, monkeypatch=monkeypatch)
    assert short_old and _ids(pg_engine, "발", contact=True) == short_old


def test_three_chars_and_unsafe_terms_keep_the_old_query_text(pg_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    """세 글자 이상 · ``%`` ``_`` 역슬래시 줄바꿈이 든 낱말 · blob 켠 조건은 환경변수를 꺼도 켜도 같은 문장이다."""
    cases = ["김민준", "abc", "5678", "a%", "_", "a\\", "a\nb"]
    for term in cases:
        on = _sql(term)
        monkeypatch.setenv(column_mod.ENV_FLAG, "0")
        off = _sql(term)
        monkeypatch.delenv(column_mod.ENV_FLAG)
        assert on == off, term
        assert "erp_search_text" not in on
    blob_on = str(erp_order_dashboard_search_predicate("%김%", include_structured_data_blob=True).compile(
        dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "erp_search_text" not in blob_on


def test_env_flag_off_forces_the_old_path(pg_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "erp_search_text" in _sql("김")
    monkeypatch.setenv(column_mod.ENV_FLAG, "0")
    assert "erp_search_text" not in _sql("김")


def test_editing_an_order_updates_the_columns_and_the_search(pg_engine: Engine) -> None:
    """ORM 으로 넣고 고쳐도 트리거가 칸을 따라 바꾸고 새 낱말로 찾아진다."""
    with Session(pg_engine) as session:
        order = Order(**{**_row(999, None), "customer_name": "카카", "is_erp_order": True})
        order.structured_data = _sd(999)
        session.add(order)
        session.commit()
        oid = order.id
        assert oid in _ids(pg_engine, "카카", contact=False)
        assert oid in _ids(pg_engine, "카카", contact=True)
        assert oid not in _ids(pg_engine, "쿠쿠", contact=False)

        order.customer_name = "쿠쿠"
        sd = dict(order.structured_data)
        sd["items"] = [{"product_name": "타타", "name": "n"}]
        order.structured_data = sd
        session.commit()
        assert oid in _ids(pg_engine, "쿠쿠", contact=True)
        assert oid not in _ids(pg_engine, "카카", contact=False)
        assert oid in _ids(pg_engine, "타타", contact=False)
        assert oid not in _ids(pg_engine, "타타", contact=True)  # 품목은 연락처 칸에 없다

        order.is_erp_order = False  # 비 ERP 로 바뀌면 경로 값은 빠진다
        session.commit()
        assert oid not in _ids(pg_engine, "타타", contact=False)
        assert oid in _ids(pg_engine, "쿠쿠", contact=False)

        full, contact = session.execute(
            text("SELECT erp_search_text, erp_search_text_contact FROM orders WHERE id = :i"), {"i": oid}
        ).one()
        assert full.splitlines()[0] == str(oid) and "쿠쿠" in contact


def test_orm_reads_and_writes_never_mention_the_columns() -> None:
    """models 에 선언하지 않았으므로 주문 SELECT · INSERT 문장에 칸이 없다(칸이 없는 DB 에서도 산다)."""
    select_sql = str(select(Order).compile(dialect=postgresql.dialect()))
    insert_sql = str(insert(Order.__table__).compile(dialect=postgresql.dialect()))
    assert "erp_search_text" not in select_sql and "erp_search_text" not in insert_sql


def test_without_the_columns_the_old_path_is_used_and_orders_still_load(
    pg_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """코드가 마이그레이션보다 먼저 뜬 경우: 칸이 없어도 검색 · 주문 읽기 · 쓰기가 그대로 돈다. 칸이 생기면 (기억이 만료된 뒤) 새 길."""
    with pg_engine.begin() as conn:
        _downgrade(conn)
    try:
        column_mod.reset_column_check_cache()
        assert column_mod.short_term_column_available() is False
        assert "erp_search_text" not in _sql("김")
        assert _ids(pg_engine, "김", contact=False)  # 옛 길로 실제 실행된다
        with Session(pg_engine) as session:
            order = session.execute(select(Order).limit(1)).scalar_one()
            order.product = "읽고 쓰기"
            session.commit()
        # 마이그레이션이 돌아 빈 칸이 생겨도, 다 채워지기 전에는 옛 길(새 길이면 옛 주문이 빠진다).
        with pg_engine.begin() as conn:
            _upgrade(conn)
        clock = {"now": column_mod.time.monotonic() + column_mod.NEGATIVE_TTL_SECONDS + 1}
        monkeypatch.setattr(column_mod.time, "monotonic", lambda: clock["now"])
        assert column_mod.short_term_column_available() is False
        assert backfill.run(pg_engine, apply=True, batch=64, pause=0)["remaining"] == 0
        assert column_mod.short_term_column_available() is False  # 아직 기억 안
        clock["now"] += column_mod.NEGATIVE_TTL_SECONDS + 1
        assert column_mod.short_term_column_available() is True
    finally:
        with pg_engine.begin() as conn:
            _upgrade(conn)
        backfill.run(pg_engine, apply=True, pause=0)
        column_mod.reset_column_check_cache()


def _null_one_row(engine: Engine) -> int:
    """트리거를 잠깐 끄고 주문 한 줄의 칸을 비운다(마이그레이션 직후 · 채우기 전 상태 흉내)."""
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE orders DISABLE TRIGGER {mig.TRIGGER}"))
        oid = conn.execute(
            text("UPDATE orders SET erp_search_text = NULL, erp_search_text_contact = NULL "
                 "WHERE id = (SELECT min(id) FROM orders) RETURNING id")
        ).scalar_one()
        conn.execute(text(f"ALTER TABLE orders ENABLE TRIGGER {mig.TRIGGER}"))
    return oid


def test_an_unfilled_row_keeps_the_old_path_until_backfill_finishes(pg_engine: Engine) -> None:
    """빈 줄이 하나라도 있으면 옛 길. 채우기 도구가 그 줄을 채우면(다음 확인에서) 새 길."""
    _null_one_row(pg_engine)
    try:
        column_mod.reset_column_check_cache()
        assert column_mod.short_term_column_available() is False
        dry = backfill.run(pg_engine, apply=False)
        assert dry["remaining"] == 1 and dry["filled"] == 0
        done = backfill.run(pg_engine, apply=True, pause=0)
        assert done["filled"] == 1 and done["remaining"] == 0
        column_mod.reset_column_check_cache()
        assert column_mod.short_term_column_available() is True
    finally:
        backfill.run(pg_engine, apply=True, pause=0)
        column_mod.reset_column_check_cache()


def test_a_disabled_trigger_keeps_the_old_path(pg_engine: Engine) -> None:
    """트리거가 꺼져 있으면 새로 저장한 주문이 칸에 안 들어가므로 옛 길."""
    with pg_engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE orders DISABLE TRIGGER {mig.TRIGGER}"))
    try:
        column_mod.reset_column_check_cache()
        assert column_mod.short_term_column_available() is False
    finally:
        with pg_engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE orders ENABLE TRIGGER {mig.TRIGGER}"))
        column_mod.reset_column_check_cache()


def test_backfill_values_match_what_the_trigger_writes(pg_engine: Engine) -> None:
    """나눠 채우기 식과 트리거 식이 같은 글을 만든다(같은 함수에서 나온 두 식이 어긋나지 않는다)."""
    with pg_engine.begin() as conn:
        before = dict(conn.execute(text("SELECT id, erp_search_text || '|' || erp_search_text_contact FROM orders")).all())
        conn.execute(text("UPDATE orders SET id = id"))  # 트리거가 다시 쓴다
        after = dict(conn.execute(text("SELECT id, erp_search_text || '|' || erp_search_text_contact FROM orders")).all())
    assert before == after


def test_backfill_skips_when_another_run_holds_the_lock(pg_engine: Engine) -> None:
    """배포와 밤 작업이 겹쳐도 한쪽만 돈다."""
    with pg_engine.connect() as holder:
        holder.execute(text("SELECT pg_advisory_lock(:k)"), {"k": backfill.ADVISORY_LOCK_KEY})
        try:
            assert backfill.run(pg_engine, apply=True)["skipped"] == "another_run_holds_lock"
        finally:
            holder.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": backfill.ADVISORY_LOCK_KEY})
            holder.commit()


def test_column_check_runs_once_per_process_not_per_request(pg_engine: Engine) -> None:
    """칸 확인 쿼리는 여러 번 검색해도 한 번만 나간다."""
    probes: list[str] = []

    def _count(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        if "pg_attribute" in statement:
            probes.append(statement)

    column_mod.reset_column_check_cache()
    event.listen(pg_engine, "before_cursor_execute", _count)
    try:
        for term in ["김", "민", "윤", "1", "서", "박"]:
            _sql(term)
            _sql(term, contact=True)
    finally:
        event.remove(pg_engine, "before_cursor_execute", _count)
    assert len(probes) == 1


def test_probe_failure_falls_back_to_the_old_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """확인 쿼리가 실패하면(연결 오류 등) 옛 길이고, 요청은 죽지 않는다."""
    # connect_timeout: 윈도우에서는 닫힌 주소에 붙을 때 기본 한도 130초를 끝까지 기다린다.
    bad = create_engine("postgresql+" + PG_SQLALCHEMY_DRIVER + "://u:p@127.0.0.1:1/none?connect_timeout=2", poolclass=NullPool)
    try:
        column_mod.set_probe_engine(bad)
        assert column_mod.short_term_column_available() is False
        assert "erp_search_text" not in _sql("김")
    finally:
        bad.dispose()
        column_mod.set_probe_engine(None)
