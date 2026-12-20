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
from tests.support.whole_document_sql import whole_document_refs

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


def _capture(pg_session, call):
    """``call()`` 동안 나간 SQL 문장과, 문장마다 DB 가 돌려준 줄 수를 모은다."""
    statements: list[str] = []
    counts: list[int] = []

    def before(conn, cursor, statement, *args):
        statements.append(statement)

    def after(conn, cursor, statement, params, context, executemany):
        counts.append(cursor.rowcount)

    engine = pg_session.get_bind()
    event.listen(engine, "before_cursor_execute", before)
    event.listen(engine, "after_cursor_execute", after)
    try:
        call()
    finally:
        event.remove(engine, "before_cursor_execute", before)
        event.remove(engine, "after_cursor_execute", after)
    return statements, counts


def test_verdict_prefilter_adds_condition_without_extra_queries(pg_session):
    """PostgreSQL 에서는 첫 읽기에 ``@>`` 조건이 실제로 붙고, 쿼리 수는 켠 쪽 · 끈 쪽 모두 정확히 2번이다.

    화면(foms/api/cs/dashboard.py)은 ``prefilter`` 를 넘기지 않고 기본값에 기댄다. 그래서 켜진 쪽도
    인자 없이 불러, 기본값이 꺼지면 이 시험이 깨지게 한다. 쿼리 수는 두 쪽을 서로 견주지 않고 숫자로 못박는다
    (두 쪽에 똑같이 한 번씩 더 붙어도 깨지게). 첫 읽기는 as_log 가지만 받는다 — 문서 통째를 어떤 이름 ·
    어떤 함수로 감싸 실어도 깨진다.
    """
    from models import Order

    ids = seed_prefilter_samples(pg_session, "PGQ")
    pg_session.flush()
    only_mine = lambda q: q.filter(Order.id.in_(ids.values()))  # noqa: E731
    on, _ = _capture(pg_session, lambda: av.load_as_visits(pg_session, ADMIN, today=TODAY, period="recent",
                                                           scope_filter=only_mine))
    off, _ = _capture(pg_session, lambda: av.load_as_visits(pg_session, ADMIN, today=TODAY, period="recent",
                                                            scope_filter=only_mine, prefilter=False))
    # 1번: as_log 가지만 받는 첫 읽기 · 2번: 기간에 줄이 생기는 주문만 줄째 읽기(사진 붙은 회차가 없어 사진 읽기는 없다).
    assert len(on) == 2, on
    assert len(off) == 2, off
    assert "@>" in on[0] and not any("@>" in sql for sql in off)
    for first in (on[0], off[0]):
        assert "->" in first and whole_document_refs(first) == [], first
    assert whole_document_refs(on[1]) and whole_document_refs(off[1])


def test_verdict_prefilter_drops_orders_without_verdict_record(pg_session):
    """화면이 부르는 그대로(인자 없이) 부를 때, 첫 읽기가 판정 기록 있는 주문만 DB 에서 받아 온다.

    조건 상수만 따로 재면 함수 안 조건이 느슨해져도(예: ``@> '[{}]'`` · 메모 기록까지 받기) 통과하므로,
    함수가 실제로 보낸 첫 쿼리의 받은 줄 수를 잰다(결과가 같아도 읽는 건수가 줄어야 한다).
    기간(전부 · 최근 · 지난 것) · 찾는 말 · 주문 하나만 보기마다 따로 재서, 어느 한 갈래에서만 거르기를
    건너뛰어도 깨지게 한다.
    """
    from models import Order

    ids = seed_prefilter_samples(pg_session, "PGDROP")
    pg_session.flush()
    only_mine = lambda q: q.filter(Order.id.in_(ids.values()))  # noqa: E731
    # 판정(type == "verdict") 기록이 하나라도 든 목록 — 지운 판정 · 이상한 판정 값도 DB 에서는 받는다.
    with_verdict = len({"deleted", "recent", "older", "rounds", "bad_value"})
    cases = [
        (dict(period=""), with_verdict, len(ids)),
        (dict(period="recent"), with_verdict, len(ids)),
        (dict(period="older"), with_verdict, len(ids)),
        (dict(period="", query_text="PGDROP-rounds"), with_verdict, len(ids)),
        (dict(period="recent", query_text="없는 이름"), with_verdict, len(ids)),
        (dict(period="", focus_order_id=ids["rounds"]), 1, 1),
        (dict(period="older", focus_order_id=ids["memo_only"]), 0, 1),
        (dict(period="", focus_order_id=ids["not_list"]), 0, 1),
    ]
    for kwargs, want_on, want_off in cases:
        _, on = _capture(pg_session, lambda: av.load_as_visits(pg_session, ADMIN, today=TODAY,
                                                               scope_filter=only_mine, **kwargs))
        _, off = _capture(pg_session, lambda: av.load_as_visits(pg_session, ADMIN, today=TODAY,
                                                                scope_filter=only_mine, prefilter=False, **kwargs))
        assert on[0] == want_on, (kwargs, on[0])
        assert off[0] == want_off, (kwargs, off[0])
