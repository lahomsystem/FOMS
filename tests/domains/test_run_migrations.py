"""tools/ops/run_migrations.py — 잠금 실패(55P03)일 때만 다시 한다 (설계서 2026-12-21 railway-risk 2.3 · 2.7)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

_PATH = Path(__file__).resolve().parents[2] / "tools" / "ops" / "run_migrations.py"
_SPEC = importlib.util.spec_from_file_location("run_migrations_under_test", _PATH)
run_migrations = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(run_migrations)


class _FakePgError(Exception):
    """psycopg(3) 예외 흉내 — ``.sqlstate`` 를 단다."""

    def __init__(self, sqlstate: str) -> None:
        super().__init__(f"fake pg error {sqlstate}")
        self.sqlstate = sqlstate


def _sa_error(sqlstate: str) -> OperationalError:
    """SQLAlchemy 가 DBAPI 예외를 감싼 모양 그대로."""
    return OperationalError("ALTER TABLE orders ...", {}, _FakePgError(sqlstate))


class _Upgrader:
    """앞 몇 번은 정해 둔 예외를 던지고 그 뒤는 성공하는 가짜 upgrade."""

    def __init__(self, failures: list[BaseException]) -> None:
        self.failures = list(failures)
        self.calls = 0

    def __call__(self) -> None:
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)


@pytest.fixture
def reports(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """Sentry 보고를 가로채 무엇이 올라갔는지 모은다."""
    seen: list[BaseException] = []
    monkeypatch.setattr(run_migrations, "_report_failure", seen.append)
    return seen


def _no_describe() -> str:
    return "  (시험)"


def test_lock_not_available_is_retried_with_backoff_then_succeeds(reports) -> None:
    upgrader = _Upgrader([_sa_error("55P03"), _sa_error("55P03")])
    slept: list[float] = []
    assert run_migrations.run(upgrade=upgrader, sleep=slept.append, describe=_no_describe) == 0
    assert upgrader.calls == 3
    assert slept == [5, 10]
    assert reports == []


def test_lock_not_available_gives_up_after_six_attempts(reports) -> None:
    upgrader = _Upgrader([_sa_error("55P03")] * 10)
    slept: list[float] = []
    assert run_migrations.run(upgrade=upgrader, sleep=slept.append, describe=_no_describe) == 1
    assert upgrader.calls == 6
    assert slept == [5, 10, 20, 30, 30]
    assert len(reports) == 1


@pytest.mark.parametrize(
    "error",
    [
        _sa_error("57014"),  # statement_timeout — 다시 해도 같은 곳에서 또 120초를 쓴다
        _sa_error("42P01"),  # 없는 표 — 마이그레이션 결함
        RuntimeError("[ALEMBIC] 마이그레이션 잠금을 600초 안에 못 잡았다"),  # advisory lock 상한
    ],
)
def test_other_errors_fail_immediately_without_retry(reports, error) -> None:
    upgrader = _Upgrader([error])
    slept: list[float] = []
    assert run_migrations.run(upgrade=upgrader, sleep=slept.append, describe=_no_describe) == 1
    assert upgrader.calls == 1
    assert slept == []
    assert reports == [error]


def test_error_code_found_through_cause_chain() -> None:
    try:
        try:
            raise _sa_error("55P03")
        except OperationalError as inner:
            raise RuntimeError("alembic 이 감싼 오류") from inner
    except RuntimeError as outer:
        assert run_migrations.error_code_of(outer) == "55P03"
    assert run_migrations.error_code_of(ValueError("plain")) is None


def test_report_failure_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    run_migrations._report_failure(RuntimeError("boom"))  # Sentry 가 없어도 조용히 지나간다


def test_lock_failure_prints_blockers_each_attempt(reports, capsys) -> None:
    calls: list[int] = []

    def describe() -> str:
        calls.append(1)
        return "  pid=4242 app=web 트랜잭션 나이=40초 쿼리 나이=39초 쿼리='UPDATE orders'"

    upgrader = _Upgrader([_sa_error("55P03")])
    assert run_migrations.run(upgrade=upgrader, sleep=lambda s: None, describe=describe) == 0
    out = capsys.readouterr().out
    assert calls == [1] and "pid=4242" in out and "표 잠금을 쥐고 있는 쪽" in out


def test_statement_timeout_prints_two_escape_routes(reports, capsys) -> None:
    upgrader = _Upgrader([_sa_error("57014")])
    assert run_migrations.run(upgrade=upgrader, sleep=lambda s: None, describe=_no_describe) == 1
    out = capsys.readouterr().out
    assert "FOMS_MIGRATION_STATEMENT_TIMEOUT_MS" in out and "0=끔" in out
    assert "SET LOCAL statement_timeout = 0" in out
    assert len(reports) == 1


def test_missing_revision_prints_redeploy_guidance(reports, capsys) -> None:
    from alembic.util import CommandError

    error = CommandError("Can't locate revision identified by 'zz_newer'")
    upgrader = _Upgrader([error])
    assert run_migrations.run(upgrade=upgrader, sleep=lambda s: None, describe=_no_describe) == 1
    out = capsys.readouterr().out
    assert "DB 에는 이미 그 리비전까지 올라갔다" in out and "파일은 남긴 채" in out
    assert upgrader.calls == 1 and reports == [error]


def test_other_errors_print_no_guidance(reports, capsys) -> None:
    run_migrations.run(upgrade=_Upgrader([_sa_error("42P01")]), sleep=lambda s: None, describe=_no_describe)
    out = capsys.readouterr().out
    assert "빠져나갈 길" not in out and "리비전까지 올라갔다" not in out and "쥐고 있는 쪽" not in out


def test_describe_blockers_now_without_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert "DATABASE_URL" in run_migrations.describe_blockers_now()
