"""완료 탭 AS 방문 줄 — 판정 기록 미리 거르기(``@>``)가 줄 목록을 바꾸지 않는다는 증명 (PGTEST-00 lane).

SQLite 에서는 미리 거르기가 꺼져 있어 맞대기가 같은 길끼리가 된다. 진짜 ``@>`` 조건이 걸린 결과와
안 건 결과의 줄 목록이 순서까지 같은지는 여기서만 잴 수 있다.
``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

from foms.services.cs import completion_as_visits as av
from tests.domains.test_completion_as_visits import _verdict, seed_out_of_scope_as_orders, seed_prefilter_samples
from tests.support.whole_document_sql import (
    assert_thin_read,
    capture_reads,
    select_list,
    whole_document_refs,
)

TODAY = datetime.date(2026, 12, 16)
ADMIN = SimpleNamespace(as_installer=True, name="관리자", username="pg_admin")
# AS 담당이 아닌 일반 직원(기사 본인) — 화면은 누가 부르든 같은 첫 읽기를 내야 한다.
STAFF = SimpleNamespace(as_installer=False, name="김대수", username="pg_kim", role="STAFF", team="CS", id=None)
# 첫 읽기 허용 목록 — 주문 번호 · 상태, as_log 와 AS 차수 목록 두 가지. 칸을 하나라도 더 싣거나 경로가 바뀌면 깨진다.
FIRST_READ_COLUMNS = ["orders.id AS orders_id", "orders.status AS orders_status",
                      "(orders.structured_data -> %(structured_data_1)s) -> %(param_1)s AS anon_1",
                      "(orders.structured_data -> %(structured_data_2)s) -> %(param_2)s AS anon_2"]
FIRST_READ_BINDS = ["shipment", "as_log", "as_lifecycle", "cycles"]
FIRST_READ_NAMES = ["orders_id", "orders_status", "anon_1", "anon_2"]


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
    assert {r["order_id"] for r in mine} == {ids["none"], ids["recent"], ids["older"], ids["rounds"]}


def _capture(pg_session, call):
    """``call()`` 동안 나간 SQL 문장과, 문장마다 DB 가 돌려준 줄 수를 모은다."""
    _, reads = capture_reads(pg_session.get_bind(), call)
    return [r.sql for r in reads], [r.rowcount for r in reads]


def _is_photo_read(sql) -> bool:
    """AS 사진(첨부) 읽기인가 — 완료 기록에 묶인 줄이 있을 때만 묶음으로 한 번 나간다."""
    return "FROM order_attachments" in sql


def _has_verdict_record(log) -> bool:
    return isinstance(log, list) and any(isinstance(e, dict) and e.get("type") in ("verdict", "completion") for e in log)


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
    # 1번: as_log 가지만 받는 첫 읽기 · 2번: 기간에 줄이 생기는 주문만 줄째 읽기.
    # 3번: 판정 없이 [AS 처리 완료]로 끝낸 방문(none)의 사진 — 줄마다가 아니라 묶음으로 한 번만 읽는다.
    assert len(on) == 3, on
    assert len(off) == 3, off
    assert _is_photo_read(on[2]) and _is_photo_read(off[2])
    assert "@>" in on[0] and not any("@>" in sql for sql in off)
    for first in (on[0], off[0]):
        assert select_list(first) == FIRST_READ_COLUMNS, first
    assert whole_document_refs(on[1]) and whole_document_refs(off[1])


def test_first_read_is_only_the_verdict_as_log_for_every_caller(pg_session):
    """화면 그대로(범위 거르기 없음 · 미리 거르기 기본값) 누가 불러도 첫 읽기는 허용 목록 그대로다.

    칸 목록 글자 · 경로 바인드 값 · 돌려받은 칸이 정해 둔 그대로이고, DB 가 실제로 돌려준 값이
    판정 기록 든 주문의 as_log 와 정확히 같다(통째 문서 · shipment 가지 · 판정 없는 주문이 섞이면 깨진다).
    시험 DB 는 시험마다 거래를 되돌리는 새 DB 라, 범위 거르기 없이 불러도 이 표본만 보인다.
    """
    ids = seed_prefilter_samples(pg_session, "PGALL")
    # 범위 밖 주문(AS 판정 없음 · 지움 · ERP 아님 · 초안)도 최근 판정을 든 채 함께 있다 — 첫 읽기에 섞이면 깨진다.
    outside = seed_out_of_scope_as_orders(pg_session, "PGALL")
    pg_session.flush()
    from models import Order

    logs = {oid: pg_session.get(Order, oid).structured_data["shipment"]["as_log"] for oid in ids.values()}
    with_verdict = {oid for oid, log in logs.items() if _has_verdict_record(log)}
    assert len(with_verdict) == 6 and len(ids) - len(with_verdict) >= 5
    cases = [dict(period=""), dict(period="recent"), dict(period="older"), dict(period="", query_text="PGALL-rounds"),
             dict(period="recent", query_text="없는 이름"), dict(period="", focus_order_id=ids["rounds"]),
             dict(period="older", focus_order_id=ids["memo_only"])]
    for user in (ADMIN, STAFF):
        for kwargs in cases:
            _, reads = capture_reads(pg_session.get_bind(),
                                     lambda: av.load_as_visits(pg_session, user, today=TODAY, **kwargs))
            first = reads[0]
            assert_thin_read(first, columns=FIRST_READ_COLUMNS, binds=FIRST_READ_BINDS, names=FIRST_READ_NAMES)
            focus = kwargs.get("focus_order_id")
            want = {oid for oid in with_verdict if not focus or oid == focus}
            got = {row[0]: row[2] for row in first.rows}
            assert set(got) == want, (user.username, kwargs, sorted(got), sorted(want))
            assert not set(got) & set(outside.values()), (user.username, kwargs)
            assert all(got[oid] == logs[oid] for oid in got), (user.username, kwargs)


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
    # 판정 · 완료(type == "verdict" / "completion") 기록이 하나라도 든 목록 — 지운 판정 · 이상한 판정 값도 DB 에서는 받는다.
    with_verdict = len({"none", "deleted", "recent", "older", "rounds", "bad_value"})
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


# 표본에서 따로 셈한 줄 — (표본 이름, 판정 기록 id), 날짜 늦은 순. 오늘 12-16 기준 최근 30일 = 11-16 부터.
# recent r1 12-15 19시 · none c1 12-15 18시 · rounds m2 12-14 · rounds m1 12-10 · older o1 10-01 · rounds m3 09-01.
# 지운 판정 · 판정 값이 이상한 기록 · 메모 · 접수만 든 주문은 줄이 되지 않는다. 판정 없이 [AS 처리 완료]로 끝낸
# 방문(none)은 2026-12-22(C7)부터 줄이 된다.
EXPECTED_LINES = {
    "": [("recent", "r1"), ("none", "c1"), ("rounds", "m2"), ("rounds", "m1"), ("older", "o1"), ("rounds", "m3")],
    "recent": [("recent", "r1"), ("none", "c1"), ("rounds", "m2"), ("rounds", "m1")],
    "older": [("older", "o1"), ("rounds", "m3")],
}
# 판정 · 완료 기록이 하나라도 든 표본 — 미리 거르기가 DB 에서 받아 와야 하는 주문.
WITH_VERDICT_KEYS = {"none", "deleted", "recent", "older", "rounds", "bad_value"}


def _real_user(session, username, name, *, as_installer, role, team="CS"):
    """화면이 넘기는 것과 같은 진짜 계정 행(``models.User``)."""
    from werkzeug.security import generate_password_hash

    from models import User

    user = User(username=username, password=generate_password_hash("x"), role=role, team=team, name=name)
    user.as_installer = as_installer
    session.add(user)
    session.flush()
    return user


def _order_ids_of(read):
    """줄째 읽기가 DB 에서 실제로 받아 온 주문 번호들."""
    assert read.names and read.rows is not None, read.sql
    pos = read.names.index("orders_id")
    return sorted(r[pos] for r in read.rows)


def test_screen_arguments_read_thin_and_second_read_only_hit_orders(pg_session, monkeypatch):
    """화면(foms/api/cs/dashboard.py)이 넘기는 그대로 — 진짜 계정 행 · ``view_url`` · 범위 거르기 · 기본값 미리 거르기.

    1. 첫 읽기는 허용 목록 그대로이고, DB 가 돌려준 주문은 판정 기록 든 주문뿐이다(미리 거르기가 걸렸다).
    2. 두 번째(줄째) 읽기는 표본에서 따로 셈한 "그 기간에 줄이 생기는 주문" 번호만 받아 온다 —
       기간 · 범위 · 주문 하나 보기를 무시하거나 판정 든 주문을 다 읽으면 깨진다. 줄이 없으면 두 번째 읽기도 없다.
       그 뒤에는 완료 기록 줄이 보일 때의 사진 읽기 한 번만 허용한다.
    3. 돌려준 줄은 켬 · 끔 맞대기가 아니라 표본에서 따로 셈한 줄과 순서까지 같다.
    """
    from foms.api.cs import dashboard as dash
    from models import Order

    # 영업 계정이면 프리랜서 설정을 따로 읽는다(요청 안에서는 한 번). 여기서 셀 읽기가 아니라 시험 밖 DB 를 부르므로 끈다.
    monkeypatch.setattr("foms.services.erp_permissions.is_list_freelancer", lambda _user: False)
    ids = seed_prefilter_samples(pg_session, "PGSCR")
    outside = set(seed_out_of_scope_as_orders(pg_session, "PGSCR").values())
    boss = _real_user(pg_session, "pg_scr_boss", "관리자", as_installer=True, role="ADMIN")
    kim = _real_user(pg_session, "pg_scr_kim", "김대수", as_installer=False, role="STAFF")
    stranger = _real_user(pg_session, "pg_scr_other", "남남", as_installer=False, role="STAFF", team="SALES")
    pg_session.flush()
    verdict_ids = {ids[k] for k in WITH_VERDICT_KEYS}
    only_mine = lambda q: q.filter(Order.id.in_(ids.values()))  # noqa: E731
    only_two = lambda q: q.filter(Order.id.in_([ids["recent"], ids["older"], ids["memo_only"]]))  # noqa: E731
    scopes = {"범위 없음": (None, set(ids.values())), "내 표본": (only_mine, set(ids.values())),
              "둘만": (only_two, {ids["recent"], ids["older"], ids["memo_only"]})}
    cases = [dict(period=""), dict(period="recent"), dict(period="older"),
             dict(period="", query_text="PGSCR-rounds"), dict(period="recent", query_text="없는 이름"),
             dict(period="", focus_order_id=ids["rounds"]), dict(period="recent", focus_order_id=ids["older"]),
             dict(period="older", focus_order_id=ids["memo_only"])]
    for user, sees_lines in ((boss, True), (kim, True), (stranger, False)):
        for scope_name, (scope, visible) in scopes.items():
            for kwargs in cases:
                label = (user.username, scope_name, kwargs)
                focus = kwargs.get("focus_order_id")
                in_scope = {oid for oid in visible if not focus or oid == focus}
                lines = [(k, v) for k, v in EXPECTED_LINES[kwargs["period"]] if ids[k] in in_scope]
                hit_orders = sorted({ids[k] for k, _v in lines})
                needle = kwargs.get("query_text", "")
                want_lines = [f"asv-{ids[k]}-{v}" for k, v in lines
                              if sees_lines and (not needle or needle.lower() in f"pgscr-{k} {ids[k]}")]
                rows, reads = capture_reads(pg_session.get_bind(), lambda: av.load_as_visits(
                    pg_session, user, today=TODAY, scope_filter=scope, view_url=dash._att_view_url, **kwargs))
                assert_thin_read(reads[0], columns=FIRST_READ_COLUMNS, binds=FIRST_READ_BINDS, names=FIRST_READ_NAMES)
                assert sorted(row[0] for row in reads[0].rows) == sorted(verdict_ids & in_scope), label
                assert not outside & {row[0] for row in reads[0].rows}, label
                if hit_orders:
                    # 사진 읽기는 완료 기록 줄(none)이 이 사람 화면에 실제로 남을 때만 한 번 — 못 보는 줄 때문에 읽지 않는다.
                    photo_reads = 1 if f"asv-{ids['none']}-c1" in want_lines else 0
                    assert len(reads) == 2 + photo_reads, (label, [r.sql for r in reads])
                    assert all(_is_photo_read(r.sql) for r in reads[2:]), label
                    assert whole_document_refs(reads[1].sql), label
                    assert _order_ids_of(reads[1]) == hit_orders, label
                    assert not outside & set(_order_ids_of(reads[1])), label
                else:
                    assert len(reads) == 1, (label, [r.sql for r in reads])
                assert _ids(rows) == want_lines, label


def seed_old_verdict_orders(session, tag, count):
    """지난 판정(2026-09~10 — 오늘 12-16 기준 30일 밖)만 든 주문 ``count`` 건. 판정 든 주문 수를 5건 넘게 늘리는 용도."""
    from models import Order

    ids = []
    for n in range(count):
        order = Order(received_date="2026-08-01", customer_name=f"{tag}-old-{n}", phone="010-1111-2222", address="Suwon",
                      product="붙박이", status="AS_COMPLETED", is_erp_order=True, as_axis_status="resolved",
                      structured_data={"parties": {"customer": {"name": f"{tag}-old-{n}"}},
                                       "shipment": {"as_log": [_verdict(f"w{n}", f"2026-10-0{1 + n % 9}T10:00:00")],
                                                    "construction_workers": ["김대수"]}})
        session.add(order)
        session.flush()
        ids.append(order.id)
    return ids


def test_second_read_stays_on_hit_orders_even_with_many_verdict_orders(pg_session):
    """판정 든 주문이 5건을 훨씬 넘어도(운영은 20건 이상) 줄째 읽기는 그 기간에 줄이 생기는 주문만 받아 온다.

    표본(판정 든 주문 5건)에 지난 판정만 든 주문 30건을 더한다. 화면 인자 그대로(범위 거르기 없음 · 기본 미리 거르기)
    기간마다 첫 읽기가 판정 · 완료 든 주문 전부(36건)를 받고, 두 번째 읽기는 기간에 줄이 생기는 주문 번호와 정확히 같아야 한다 —
    "판정 든 주문이 많으면 기간 무관 전부 줄째 읽기"로 바뀌면 최근 화면에서 깨진다.
    """
    from foms.api.cs import dashboard as dash

    ids = seed_prefilter_samples(pg_session, "PGBIG")
    seed_out_of_scope_as_orders(pg_session, "PGBIG")
    olds = seed_old_verdict_orders(pg_session, "PGBIG", 30)
    boss = _real_user(pg_session, "pg_big_boss", "관리자", as_installer=True, role="ADMIN")
    pg_session.flush()
    verdict_ids = {ids[k] for k in WITH_VERDICT_KEYS} | set(olds)
    assert len(verdict_ids) == 36
    hit = {"": {ids["none"], ids["recent"], ids["older"], ids["rounds"]} | set(olds),
           "recent": {ids["none"], ids["recent"], ids["rounds"]},
           "older": {ids["older"], ids["rounds"]} | set(olds)}
    for period, hit_orders in hit.items():
        rows, reads = capture_reads(pg_session.get_bind(), lambda: av.load_as_visits(
            pg_session, boss, today=TODAY, period=period, view_url=dash._att_view_url))
        assert_thin_read(reads[0], columns=FIRST_READ_COLUMNS, binds=FIRST_READ_BINDS, names=FIRST_READ_NAMES)
        assert sorted(row[0] for row in reads[0].rows) == sorted(verdict_ids), period
        # 완료 기록 줄(none)이 있는 기간만 사진을 묶음으로 한 번 더 읽는다(주문이 많아도 한 번).
        photo_reads = 1 if ids["none"] in hit_orders else 0
        assert len(reads) == 2 + photo_reads, (period, [r.sql for r in reads])
        assert all(_is_photo_read(r.sql) for r in reads[2:]), period
        assert whole_document_refs(reads[1].sql), period
        assert _order_ids_of(reads[1]) == sorted(hit_orders), period
        assert {r["order_id"] for r in rows} == hit_orders, period


def test_office_completed_cycle_passes_the_db_filter(pg_session):
    """사무실이 완료일만 적어 끝낸 AS 는 as_log 가 비어 있다 — 그래도 DB 거르기를 지나 완료한 날에 줄이 된다."""
    from tests.domains.test_completion_as_cycle_done_rows import add_cycle_order

    done = add_cycle_order(pg_session, "PG차수완료")
    never = add_cycle_order(pg_session, "PG차수열림", only_open=True)
    pg_session.flush()
    for prefilter in (True, False):
        rows = av.load_as_visits(pg_session, ADMIN, today=TODAY, period="recent", prefilter=prefilter)
        mine = [(r["order_id"], r["visit_date"], r["installer"]) for r in rows if r["order_id"] in (done.id, never.id)]
        assert mine == [(done.id, "2026-12-10", "가짜이기복")], prefilter
