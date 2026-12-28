"""M1 정산 동기화 잠금 PostgreSQL 계약 테스트 (PGTEST-00 lane).

실행은 창마다 ``commit`` 한다. 트랜잭션 잠금이면 첫 커밋에서 풀려 뒤 창을 못 지키므로, 잠금 전용 연결의
세션 잠금이 (1) 다른 연결에서는 못 잡히고 (2) 일하는 세션이 몇 번 커밋해도 남고 (3) 나가면 풀리는지를
실 PostgreSQL 에서 잰다. ``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from foms.services.integrations.naver_commerce.settle_sync import (
    SETTLE_SYNC_SKIPPED_LOCKED,
    run_settle_sync,
)
from foms.services.integrations.naver_commerce.settle_sync_lock import settle_sync_lock


class _Client:
    """호출 여부만 본다."""

    last_quota_limit_header = None

    def __init__(self) -> None:
        self.calls = 0

    def __getattr__(self, name):
        if not name.startswith("get_"):
            raise AttributeError(name)

        def _call(*_a, **_k):
            self.calls += 1
            return {"elements": [], "pagination": {"page": 1, "size": 1000, "totalPages": 1,
                                                   "totalElements": 0}}
        return _call


def test_second_connection_cannot_take_the_lock(pg_engine) -> None:
    """한 곳이 잡고 있으면 다른 연결(다른 프로세스 몫)은 기다리지 않고 못 잡는다."""
    factory = sessionmaker(bind=pg_engine)
    first, second = factory(), factory()
    try:
        with settle_sync_lock(first) as got_first:
            assert got_first is True
            with settle_sync_lock(second) as got_second:
                assert got_second is False, "두 번째 실행이 잠금을 잡았다 — 행이 두 벌 들어간다"
        with settle_sync_lock(second) as after:
            assert after is True, "나갔는데도 잠금이 남았다"
    finally:
        first.close()
        second.close()


def test_lock_survives_commits_of_the_working_session(pg_engine) -> None:
    """일하는 세션이 몇 번 커밋해도 잠금은 남는다(트랜잭션 잠금이었다면 첫 커밋에서 풀렸다)."""
    factory = sessionmaker(bind=pg_engine)
    worker, other = factory(), factory()
    try:
        with settle_sync_lock(worker) as got:
            assert got is True
            for _ in range(3):
                worker.execute(text("SELECT 1"))
                worker.commit()
            with settle_sync_lock(other) as got_other:
                assert got_other is False, "커밋 뒤 잠금이 풀려 겹침이 생긴다"
    finally:
        worker.close()
        other.close()


def test_run_settle_sync_is_skipped_while_lock_is_held(pg_engine) -> None:
    """잠금이 잡혀 있으면 run_settle_sync 는 네이버를 부르지 않고 건너뛴다."""
    factory = sessionmaker(bind=pg_engine)
    holder, runner = factory(), factory()
    client = _Client()
    try:
        with settle_sync_lock(holder):
            result = run_settle_sync(runner, client, today=date(2026, 9, 2), trigger="MANUAL",
                                     sleep=lambda _s: None)
        assert result["status"] == SETTLE_SYNC_SKIPPED_LOCKED
        assert client.calls == 0
    finally:
        holder.close()
        runner.close()
