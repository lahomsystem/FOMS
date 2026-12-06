"""Focused tests for automatic app bootstrap helpers."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

import foms.services.app_init as app_init


class _FakeReadinessSession:
    """Minimal session double for flat-column readiness checks."""

    def __init__(self, *, fail_mode: str | None = None, dialect_name: str = "postgresql") -> None:
        self.fail_mode = fail_mode
        self.executed_sql = []
        self.rollbacks = 0
        self._bind = SimpleNamespace(dialect=SimpleNamespace(name=dialect_name))

    def get_bind(self):
        return self._bind

    def execute(self, statement):
        sql = str(statement)
        self.executed_sql.append(sql)
        if self.fail_mode == "missing" and "SELECT" in sql:
            raise RuntimeError("missing-flat-columns")
        if self.fail_mode == "lock_timeout" and "SELECT" in sql:
            orig = SimpleNamespace(sqlstate="55P03")
            raise OperationalError(sql, None, orig)
        return None

    def rollback(self) -> None:
        self.rollbacks += 1


def test_verify_erp_flat_columns_ready_executes_zero_row_probe(monkeypatch, capsys):
    session = _FakeReadinessSession()
    monkeypatch.setattr(app_init, "get_db", lambda: session)

    app_init._verify_erp_flat_columns_ready()

    captured = capsys.readouterr().out
    assert any("SET LOCAL lock_timeout" in sql for sql in session.executed_sql)
    assert any("erp_measurement_date" in sql for sql in session.executed_sql)
    assert any("erp_stage_updated_at" in sql for sql in session.executed_sql)
    assert session.rollbacks == 1
    assert "ERP flat-column readiness verified." in captured


def test_verify_erp_flat_columns_ready_raises_when_probe_fails(monkeypatch):
    session = _FakeReadinessSession(fail_mode="missing")
    monkeypatch.setattr(app_init, "get_db", lambda: session)

    with pytest.raises(app_init.StartupReadinessError):
        app_init._verify_erp_flat_columns_ready()

    assert session.rollbacks == 1


def test_verify_erp_flat_columns_ready_tolerates_lock_timeout(monkeypatch, capsys):
    session = _FakeReadinessSession(fail_mode="lock_timeout")
    monkeypatch.setattr(app_init, "get_db", lambda: session)

    app_init._verify_erp_flat_columns_ready()

    captured = capsys.readouterr().out
    assert session.rollbacks == 1
    assert "lock timeout" in captured


def test_run_auto_init_uses_internal_startup_policy(monkeypatch):
    calls = []

    class _FakeAppContext:
        def __enter__(self):
            calls.append("enter_app_context")
            return self

        def __exit__(self, exc_type, exc, tb):
            calls.append("exit_app_context")
            return False

    class _FakeApp:
        def app_context(self):
            return _FakeAppContext()

    import foms.services.order_date_sync as order_date_sync_module

    # STARTUP-PURE-01: run_auto_init performs zero DB write/DDL. The create_all
    # baseline (init_db / init_wdcalculator_db) and the ERP flat-column backfill
    # were removed from the startup path (schema is owned by Alembic/predeploy;
    # backfill by the STARTUP-BACKFILL-01 CLI). Only the read-only fail-closed
    # readiness probe and the date-sync listener wiring remain.
    monkeypatch.setattr(app_init, "init_db", lambda: calls.append("init_db"))
    monkeypatch.setattr(app_init, "init_wdcalculator_db", lambda: calls.append("init_wdcalculator_db"))
    monkeypatch.setattr(
        app_init,
        "_verify_erp_flat_columns_ready",
        lambda: calls.append("verify_erp_flat_columns_ready"),
    )
    monkeypatch.setattr(
        order_date_sync_module,
        "register_date_sync_listener",
        lambda: calls.append("register_date_sync_listener"),
    )
    # MUT-CACHE-01: canonical mutation 자동 무효화 리스너도 startup 배선이다.
    # 배선이 빠지면 삭제·단계 이동이 TTL(300초)만큼 숫자판에 남는다(2026-08-10 사고).
    import foms.services.common.dashboard_cache as dashboard_cache_module

    monkeypatch.setattr(
        dashboard_cache_module,
        "register_dashboard_cache_invalidation_listener",
        lambda: calls.append("register_dashboard_cache_invalidation_listener"),
    )
    # HB-S1: 테이블 버전 카운터 훅도 startup 배선이다. 빠지면 렌더 전 304 의 신호원이
    # 통째로 사라져 화면이 낡은 본문을 재사용한다.
    import foms.services.common.table_version_counter as table_version_module

    monkeypatch.setattr(
        table_version_module,
        "register_table_version_listener",
        lambda: calls.append("register_table_version_listener"),
    )
    app_init.run_auto_init(_FakeApp())

    assert calls == [
        "enter_app_context",
        "verify_erp_flat_columns_ready",
        "register_date_sync_listener",
        "register_dashboard_cache_invalidation_listener",
        "register_table_version_listener",
        "exit_app_context",
    ]
    # Purity guarantees: no create_all baseline, no startup backfill.
    assert "init_db" not in calls
    assert "init_wdcalculator_db" not in calls
