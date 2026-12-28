"""DEAD outbox 줄 되돌리기 도구의 PostgreSQL 계약 시험 (PGTEST-00 lane).

``tools/ops/requeue_dead_side_effect_outbox.run`` 이 고른 DEAD 줄만 PENDING 으로 돌리고
다른 줄은 건드리지 않는지 고정한다. ``FOMS_TEST_DATABASE_URL`` 이 없으면 lane 이 skip 된다.
"""
from __future__ import annotations

import datetime
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from foms.services.datetime_kst import now_utc_naive
from tools.ops.requeue_dead_side_effect_outbox import main as requeue_main
from tools.ops.requeue_dead_side_effect_outbox import run
from models import DomainSideEffectOutbox, Order, OrderEvent


def _session(pg_engine):
    return sessionmaker(bind=pg_engine)()


def _marker() -> str:
    return "RQ_" + uuid.uuid4().hex


def _clean(pg_engine) -> None:
    with pg_engine.begin() as conn:
        conn.execute(text("DELETE FROM domain_side_effect_outbox"))


def _order_event_id(session) -> int:
    order = Order(received_date="2026-07-27", customer_name="RQ", phone="010-0000-0000",
                  address="서울", product="테스트")
    session.add(order)
    session.flush()
    event = OrderEvent(order_id=order.id, event_type="TEST_MARKER", payload={})
    session.add(event)
    session.flush()
    return event.id


def _seed(pg_engine, et, *, status, count=1, **over) -> list[int]:
    s = _session(pg_engine)
    ids = []
    try:
        base = now_utc_naive()
        event_id = _order_event_id(s)
        for i in range(count):
            row = DomainSideEffectOutbox(
                source_domain="ORDER_EVENT", order_event_id=event_id,
                effect_type=et, payload={"i": i},
                status=status, attempts=0,
                available_at=base, created_at=base,
            )
            for k, v in over.items():
                setattr(row, k, v)
            s.add(row)
            s.commit()
            ids.append(row.id)
    finally:
        s.close()
    return ids


def _dead(pg_engine, et, **over) -> int:
    over.setdefault("attempts", 10)
    over.setdefault("dead_at", now_utc_naive() - datetime.timedelta(days=1))
    over.setdefault("last_error", "boom " + "x" * 200)
    (rid,) = _seed(pg_engine, et, status="DEAD", **over)
    return rid


def _row(pg_engine, rid):
    with pg_engine.connect() as conn:
        return conn.execute(
            text(
                "SELECT status, attempts, dead_at, lease_owner_hash, lease_token, "
                "lease_expires_at, last_error FROM domain_side_effect_outbox WHERE id = :i"
            ),
            {"i": rid},
        ).one()


def test_apply_requeues_selected_dead_only(pg_engine):
    _clean(pg_engine)
    et = _marker()
    a = _dead(pg_engine, et, lease_owner_hash="d" * 64, lease_token=str(uuid.uuid4()),
              lease_expires_at=now_utc_naive())
    b = _dead(pg_engine, et)
    other = _dead(pg_engine, et)  # 고르지 않은 DEAD

    with pg_engine.connect() as conn:
        res = run(conn, ids=[a, b], apply=True)

    assert res.selected == 2 and res.requeued == 2 and res.applied is True
    for rid in (a, b):
        r = _row(pg_engine, rid)
        assert r.status == "PENDING" and r.attempts == 0
        assert r.dead_at is None
        assert r.lease_owner_hash is None and r.lease_token is None
        assert r.lease_expires_at is None
        assert r.last_error.startswith("boom")  # 원인 기록은 남김
    assert _row(pg_engine, other).status == "DEAD"


def test_non_dead_rows_in_same_id_list_untouched(pg_engine):
    _clean(pg_engine)
    et = _marker()
    dead = _dead(pg_engine, et)
    (done,) = _seed(pg_engine, et, status="DONE", attempts=2,
                    completed_at=now_utc_naive())
    (pending,) = _seed(pg_engine, et, status="PENDING", attempts=3)
    (processing,) = _seed(pg_engine, et, status="PROCESSING", attempts=4,
                          lease_owner_hash="d" * 64, lease_token=str(uuid.uuid4()),
                          lease_expires_at=now_utc_naive())

    with pg_engine.connect() as conn:
        res = run(conn, ids=[dead, done, pending, processing], apply=True)

    assert res.selected == 1 and res.requeued == 1
    assert _row(pg_engine, dead).status == "PENDING"
    assert (_row(pg_engine, done).status, _row(pg_engine, done).attempts) == ("DONE", 2)
    assert (_row(pg_engine, pending).status, _row(pg_engine, pending).attempts) == ("PENDING", 3)
    p = _row(pg_engine, processing)
    assert p.status == "PROCESSING" and p.attempts == 4 and p.lease_token is not None


def test_dry_run_changes_nothing(pg_engine):
    _clean(pg_engine)
    et = _marker()
    rid = _dead(pg_engine, et)

    with pg_engine.connect() as conn:
        res = run(conn, ids=[rid])  # 기본 dry-run

    assert res.applied is False and res.selected == 1 and res.requeued == 0
    assert len(res.rows[0][4]) == 120  # last_error 앞 120자만
    r = _row(pg_engine, rid)
    assert r.status == "DEAD" and r.attempts == 10 and r.dead_at is not None


def test_no_selector_rejected(pg_engine):
    _clean(pg_engine)
    rid = _dead(pg_engine, _marker())
    with pg_engine.connect() as conn:
        with pytest.raises(ValueError):
            run(conn, apply=True)
    assert _row(pg_engine, rid).status == "DEAD"
    assert requeue_main(["--apply"]) == 2  # CLI 도 exit 2


def test_effect_type_filter_leaves_other_types(pg_engine):
    _clean(pg_engine)
    et_a, et_b = _marker(), _marker()
    a = _dead(pg_engine, et_a)
    b = _dead(pg_engine, et_b)

    with pg_engine.connect() as conn:
        res = run(conn, effect_type=et_a, apply=True)

    assert res.requeued == 1
    assert _row(pg_engine, a).status == "PENDING"
    assert _row(pg_engine, b).status == "DEAD"


def test_limit_over_max_rejected(pg_engine):
    _clean(pg_engine)
    et = _marker()
    rid = _dead(pg_engine, et)
    with pg_engine.connect() as conn:
        with pytest.raises(ValueError):
            run(conn, effect_type=et, limit=101, apply=True)
        with pytest.raises(ValueError):
            run(conn, effect_type=et, limit=0, apply=True)
    assert _row(pg_engine, rid).status == "DEAD"
