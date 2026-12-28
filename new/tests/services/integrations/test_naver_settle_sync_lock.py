"""M1 — 정산 동기화 동시 실행 잠금 계약 (SQLite 레인; 실 PostgreSQL 잠금은 tests/postgres 쪽).

새벽 루프(RQ 밖)와 화면의 [지금 동기화](RQ 안)가 겹치면 같은 날짜 행이 두 벌 들어가 금액이 두 배로
보였다(파티션 통째 교체에 잠금도 고유 제약도 없었다). 한 번에 하나만 돌고, 못 잡은 쪽은 네이버를
부르지도 않고 이력 행도 만들지 않은 채 건너뛴다.
"""

from __future__ import annotations

from datetime import date

from db import db_session
from foms.services.integrations.naver_commerce import settle_sync
from foms.services.integrations.naver_commerce.settle_sync import (
    SETTLE_SYNC_SKIPPED_LOCKED,
    run_settle_sync,
)
from foms.services.integrations.naver_commerce.settle_sync_lock import settle_sync_lock
from models import NaverSettleDaily, NaverSettleSyncRun
from tests.services.integrations.test_naver_settle_sync import _runner

TODAY = date(2026, 9, 2)


class _EmptyClient:
    """호출 횟수만 센다 — 응답은 전부 비어 있다."""

    def __init__(self) -> None:
        self.calls = 0
        self.last_quota_limit_header = None

    def _page(self) -> dict:
        self.calls += 1
        return {"elements": [], "pagination": {"page": 1, "size": 1000, "totalPages": 1, "totalElements": 0}}

    def get_settle_daily(self, *args, **kwargs):
        return self._page()

    def get_settle_cases(self, *args, **kwargs):
        return self._page()

    def get_settle_commission_details(self, *args, **kwargs):
        return self._page()

    def get_vat_daily(self, *args, **kwargs):
        return self._page()

    def get_vat_cases(self, *args, **kwargs):
        return self._page()


def _run(client: _EmptyClient, **kwargs) -> dict:
    kwargs.setdefault("trigger", "SCHEDULE")
    return run_settle_sync(db_session, client, today=TODAY, sleep=lambda _s: None, **kwargs)


def test_second_run_is_skipped_while_another_holds_the_lock(app):
    """잠금을 쥔 실행이 있으면 두 번째는 호출 0회 · 이력 행 0개로 건너뛴다(같은 날짜 행 두 벌 방지)."""
    client = _EmptyClient()
    runs_before = db_session.query(NaverSettleSyncRun).count()
    with settle_sync_lock(db_session) as held:
        assert held is True
        result = _run(client)
    assert result["status"] == SETTLE_SYNC_SKIPPED_LOCKED and result["ok"] is False
    assert result["run_id"] is None and result["error"]
    assert client.calls == 0, "건너뛴 실행이 네이버를 불렀다"
    assert db_session.query(NaverSettleSyncRun).count() == runs_before, "건너뛴 실행이 이력 행을 남겼다"
    assert db_session.query(NaverSettleDaily).count() == 0


def test_lock_is_released_after_a_run_so_the_next_run_goes(app):
    """끝난 실행은 잠금을 놓는다 — 다음 실행(다음 날 새벽 · 다시 누르기)이 정상으로 돈다."""
    first = _run(_EmptyClient())
    second_client = _EmptyClient()
    second = _run(second_client)
    assert first["status"] == "OK" and second["status"] == "OK"
    assert second_client.calls > 0


def test_lock_is_released_when_the_run_raises(app, monkeypatch):
    """도중에 예외가 터져도 잠금은 풀린다 — 안 풀리면 그 프로세스가 죽을 때까지 동기화가 멈춘다."""
    def _boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(settle_sync, "_open_run", _boom)
    try:
        _run(_EmptyClient())
    except RuntimeError:
        pass
    with settle_sync_lock(db_session) as got:
        assert got is True


def test_dry_run_neither_takes_nor_waits_for_the_lock(app):
    """dry_run 은 아무것도 쓰지 않으니 잠금과 무관하다 — 다른 실행이 돌아도 조회 확인은 된다."""
    client = _EmptyClient()
    with settle_sync_lock(db_session):
        result = _run(client, dry_run=True)
    assert result["status"] == "OK" and result["dry_run"] is True
    assert client.calls > 0


def test_loop_retries_a_skipped_tick_instead_of_closing_the_day(app):
    """건너뛴 tick 은 '오늘 돌았다' 로 세지 않는다 — 막은 쪽이 실패하면 오늘 몫이 통째로 빈다."""
    runner = _runner()
    assert runner.records_day({"status": SETTLE_SYNC_SKIPPED_LOCKED}) is False
    assert runner.records_day({"status": "OK"}) is True
