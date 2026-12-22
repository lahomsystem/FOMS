"""SIDEFX lease 소유 확인 PostgreSQL 계약 테스트 (PGTEST-00 lane).

배포가 겹쳐 새 컨테이너가 만료 lease 를 회수한 행은 옛 worker 가 보내지 않고, 상태도 덮어쓰지
않는다. 시드 도우미는 ``test_sidefx_worker`` 것을 그대로 쓴다.
"""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import text

from foms.services.sidefx_worker import (
    claim_batch,
    finalize_failure,
    finalize_success,
    register_handler,
    run_delivery_once,
)
from models import DomainSideEffectOutbox
from tests.postgres._helpers import pg_session as _session
from tests.postgres._helpers import utc_now as _now
from tests.postgres.test_sidefx_worker import (  # noqa: F401 - _clear_registry 는 autouse fixture
    _clear_registry,
    _marker,
    _pending,
    _quiesce,
)


def test_expired_lease_row_is_not_sent(pg_engine):
    """claim 뒤 lease 가 만료됐으면(새 컨테이너가 회수할 수 있는 상태) handler 를 부르지 않는다."""
    _quiesce(pg_engine)
    et = _marker()
    ids = _pending(pg_engine, et, count=2)
    sent = []
    register_handler(et, lambda r: sent.append(r.id))

    t0 = _now()
    clock = iter([t0, t0 + datetime.timedelta(seconds=120)])  # claim 시각, 보내기 직전 시각
    last = [t0]

    def now_fn():
        last[0] = next(clock, last[0])
        return last[0]

    result = run_delivery_once(
        pg_engine, owner_hash="w" * 64, lease_token_fn=lambda: str(uuid.uuid4()),
        lease_seconds=60, now_fn=now_fn)

    assert sent == []
    assert result["claimed"] == 2 and result["done"] == 0 and result["lost"] == 2
    s = _session(pg_engine)
    try:
        for i in ids:
            r = s.get(DomainSideEffectOutbox, i)
            assert r.status == "PROCESSING"  # 상태를 바꾸지 않았다 — 회수는 expiry scan 몫
    finally:
        s.close()


def test_row_taken_by_other_lease_is_skipped_but_rest_goes_on(pg_engine):
    """앞 행을 보내는 사이 다음 행의 lease 가 남에게 넘어갔다면 그 행만 건너뛴다."""
    _quiesce(pg_engine)
    et = _marker()
    first, second = _pending(pg_engine, et, count=2)
    other_token = str(uuid.uuid4())
    sent = []

    def handler(r):
        sent.append(r.id)
        if r.id == first:  # 다른 컨테이너가 두 번째 행을 회수해 자기 lease 를 건 상태를 흉내 낸다
            with pg_engine.begin() as conn:
                # 발송 중에 행 잠금이 남아 있으면 여기서 멈춰 버린다 — 5초에 실패시킨다.
                conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                conn.execute(
                    text("UPDATE domain_side_effect_outbox SET lease_token=:t, "
                         "lease_owner_hash=:o WHERE id=:id"),
                    {"t": other_token, "o": "z" * 64, "id": second})

    register_handler(et, handler)
    result = run_delivery_once(
        pg_engine, owner_hash="w" * 64, lease_token_fn=lambda: str(uuid.uuid4()))

    assert sent == [first]
    assert result["done"] == 1 and result["lost"] == 1
    s = _session(pg_engine)
    try:
        assert s.get(DomainSideEffectOutbox, first).status == "DONE"
        r2 = s.get(DomainSideEffectOutbox, second)
        assert r2.status == "PROCESSING" and r2.lease_token == other_token  # 남의 lease 그대로
    finally:
        s.close()


def test_slow_batch_keeps_its_lease(pg_engine):
    """묶음 전체가 lease 보다 오래 걸려도, 보낼 때마다 남은 행의 lease 가 늘어 끝까지 보낸다."""
    _quiesce(pg_engine)
    et = _marker()
    ids = _pending(pg_engine, et, count=3)
    clock = [_now()]
    sent = []

    def handler(r):
        sent.append(r.id)
        clock[0] += datetime.timedelta(seconds=40)  # 3건 합계 120초 > lease 60초

    register_handler(et, handler)
    result = run_delivery_once(
        pg_engine, owner_hash="w" * 64, lease_token_fn=lambda: str(uuid.uuid4()),
        lease_seconds=60, now_fn=lambda: clock[0])

    assert sent == ids
    assert result["done"] == 3 and result["lost"] == 0


def test_finalize_does_not_overwrite_other_lease(pg_engine):
    """token 이 남의 것이면 finalize 가 상태를 덮어쓰지 않고, 내 것이면 정상 전이한다."""
    _quiesce(pg_engine)
    et = _marker()
    (row_id,) = _pending(pg_engine, et, count=1)
    mine, theirs = str(uuid.uuid4()), str(uuid.uuid4())
    s = _session(pg_engine)
    try:
        claim_batch(s, owner_hash="a" * 64, lease_token=mine, now=_now())
        s.commit()
    finally:
        s.close()
    with pg_engine.begin() as conn:  # 남이 가져간 상태
        conn.execute(text("UPDATE domain_side_effect_outbox SET lease_token=:t WHERE id=:id"),
                     {"t": theirs, "id": row_id})

    s = _session(pg_engine)
    try:
        row = s.get(DomainSideEffectOutbox, row_id)
        assert finalize_success(s, row, lease_token=mine) is False
        assert finalize_failure(s, row, error="x", lease_token=mine) == "LOST"
        s.commit()
    finally:
        s.close()
    s = _session(pg_engine)
    try:
        r = s.get(DomainSideEffectOutbox, row_id)
        assert r.status == "PROCESSING" and r.lease_token == theirs and r.completed_at is None
        assert finalize_success(s, r, lease_token=theirs) is True
        s.commit()
    finally:
        s.close()
    s = _session(pg_engine)
    try:
        assert s.get(DomainSideEffectOutbox, row_id).status == "DONE"
    finally:
        s.close()
