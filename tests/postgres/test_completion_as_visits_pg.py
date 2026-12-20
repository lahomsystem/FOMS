"""완료 탭 AS 방문 줄 — 판정 기록 미리 거르기(``@>``)가 줄 목록을 바꾸지 않는다는 증명 (PGTEST-00 lane).

SQLite 에서는 미리 거르기가 꺼져 있어 맞대기가 같은 길끼리가 된다. 진짜 ``@>`` 조건이 걸린 결과와
안 건 결과의 줄 목록이 순서까지 같은지는 여기서만 잴 수 있다.
``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

from sqlalchemy import event

from foms.services.cs import completion_as_visits as av
from tests.domains.test_completion_as_visits import seed_prefilter_samples

TODAY = datetime.date(2026, 12, 16)
ADMIN = SimpleNamespace(as_installer=True, name="관리자", username="pg_admin")


def _ids(rows):
    return [r["id"] for r in rows]


def test_verdict_prefilter_gives_same_lines_in_same_order(pg_session):
    """같은 표본에서 조건을 건 결과 == 안 건 결과(기간 · 찾는 말 · 주문 하나만 보기까지)."""
    ids = seed_prefilter_samples(pg_session, "PGPF")
    pg_session.flush()
    cases = [dict(period=""), dict(period="recent"), dict(period="older"), dict(period="", query_text="PGPF-rounds"),
             dict(period="", focus_order_id=ids["rounds"]), dict(period="", focus_order_id=ids["not_list"])]
    for kwargs in cases:
        new = av.load_as_visits(pg_session, ADMIN, today=TODAY, prefilter=True, **kwargs)
        old = av.load_as_visits(pg_session, ADMIN, today=TODAY, prefilter=False, **kwargs)
        assert _ids(new) == _ids(old), kwargs
    mine = [r for r in av.load_as_visits(pg_session, ADMIN, today=TODAY, period="") if r["order_id"] in ids.values()]
    assert {r["order_id"] for r in mine} == {ids["recent"], ids["older"], ids["rounds"]}


def test_verdict_prefilter_adds_condition_without_extra_queries(pg_session):
    """PostgreSQL 에서는 첫 읽기에 ``@>`` 조건이 실제로 붙고, 쿼리 수는 그대로다.

    화면(foms/api/cs/dashboard.py)은 ``prefilter`` 를 넘기지 않고 기본값에 기댄다. 그래서 켜진 쪽도
    인자 없이 불러, 기본값이 꺼지면 이 시험이 깨지게 한다.
    """
    seed_prefilter_samples(pg_session, "PGQ")
    pg_session.flush()
    statements: list[str] = []

    def grab(conn, cursor, statement, *args):
        statements.append(statement)

    engine = pg_session.get_bind()
    event.listen(engine, "before_cursor_execute", grab)
    try:
        av.load_as_visits(pg_session, ADMIN, today=TODAY, period="recent")
        new_count = len(statements)
        assert any("@>" in s for s in statements)
        statements.clear()
        av.load_as_visits(pg_session, ADMIN, today=TODAY, period="recent", prefilter=False)
        assert not any("@>" in s for s in statements)
        assert len(statements) == new_count
    finally:
        event.remove(engine, "before_cursor_execute", grab)


def test_verdict_prefilter_drops_orders_without_verdict_record(pg_session):
    """화면이 부르는 그대로(인자 없이) 부를 때, 첫 읽기가 판정 기록 있는 주문만 DB 에서 받아 온다.

    조건 상수만 따로 재면 함수 안 조건이 느슨해져도(예: ``@> '[{}]'``) 통과하므로, 함수가 실제로 보낸
    첫 쿼리의 받은 줄 수를 잰다(결과가 같아도 읽는 건수가 줄어야 한다).
    """
    from models import Order

    ids = seed_prefilter_samples(pg_session, "PGDROP")
    pg_session.flush()
    only_mine = lambda q: q.filter(Order.id.in_(ids.values()))  # noqa: E731
    counts: list[int] = []

    def grab(conn, cursor, statement, params, context, executemany):
        counts.append(cursor.rowcount)

    engine = pg_session.get_bind()
    event.listen(engine, "after_cursor_execute", grab)
    try:
        av.load_as_visits(pg_session, ADMIN, today=TODAY, period="", scope_filter=only_mine)
        first_on = counts[0]
        counts.clear()
        av.load_as_visits(pg_session, ADMIN, today=TODAY, period="", scope_filter=only_mine, prefilter=False)
        first_off = counts[0]
    finally:
        event.remove(engine, "after_cursor_execute", grab)
    assert first_on == len({"deleted", "recent", "older", "rounds", "bad_value"})
    assert first_off == len(ids) > first_on
