"""tools/ops/run_migrations.py — 잠금 실패(55P03)일 때만 다시 하고(설계서 2026-12-21 railway-risk 2.3 · 2.7),
DB 가 앞서 있는 되돌린 배포는 통과시킨다(설계서 2026-12-23 web-rollback-across-migration)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from alembic.util import CommandError
from sqlalchemy.exc import OperationalError

from tools.ops.revision_history import descend_from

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


@pytest.fixture(autouse=True)
def no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """``run()`` 이 이 PC 의 개발 DB 에 이력을 적거나 Sentry 에 알리지 않게 주소를 지운다."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SENTRY_DSN", raising=False)


@pytest.fixture
def reports(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """Sentry 보고를 가로채 무엇이 올라갔는지 모은다."""
    seen: list[BaseException] = []
    monkeypatch.setattr(run_migrations, "_report_failure", seen.append)
    return seen


@pytest.fixture
def warnings(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Sentry 에 남기는 경고를 가로채 (단계, 글)로 모은다."""
    seen: list[tuple[str, str]] = []
    monkeypatch.setattr("sentry_sdk.capture_message", lambda message, level: seen.append((level, message)))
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
    """되돌린 배포인지 알 수 없으면(여기서는 DB 주소가 없다) 멈추고 할 일을 알린다."""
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


def test_describe_blockers_now_without_database_url() -> None:
    assert "DATABASE_URL" in run_migrations.describe_blockers_now()


def test_rolled_back_deploy_passes_with_a_warning(reports, warnings, capsys) -> None:
    upgrader = _Upgrader([CommandError("Can't locate revision identified by 'zz_newer'")])
    run = run_migrations.run(
        upgrade=upgrader, describe=_no_describe, remember=lambda: None, is_ahead=lambda: True
    )
    assert run == 0 and upgrader.calls == 1
    [(level, message)] = warnings
    assert level == "warning" and run_migrations.DB_AHEAD_WARNING in message and "zz_newer" in message
    assert reports == []  # 실패가 아니라 경고다
    out = capsys.readouterr().out
    assert message in out and run_migrations.MISSING_REVISION_HINT not in out


def test_broken_sentry_never_stops_a_rolled_back_deploy(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(message: str, level: str) -> None:
        raise RuntimeError("Sentry 가 죽었다")

    monkeypatch.setattr("sentry_sdk.capture_message", broken)
    upgrader = _Upgrader([CommandError("Can't locate revision identified by 'zz_newer'")])
    assert run_migrations.run(upgrade=upgrader, describe=_no_describe, is_ahead=lambda: True) == 0


def test_only_a_missing_revision_can_pass_as_a_rollback(reports) -> None:
    """다른 오류까지 통과시키면 마이그레이션이 덜 된 DB 위에서 새 코드가 켜진다."""
    upgrader = _Upgrader([_sa_error("42P01")])
    assert run_migrations.run(upgrade=upgrader, describe=_no_describe, is_ahead=lambda: True) == 1


def test_history_is_saved_once_before_the_upgrade(reports) -> None:
    """올리다 멈춘 배포도 되돌릴 수 있어야 한다."""
    steps: list[str] = []
    upgrader = _Upgrader([_sa_error("55P03")])

    def upgrade() -> None:
        steps.append("올리기")
        upgrader()

    run_migrations.run(
        upgrade=upgrade, sleep=lambda s: None, describe=_no_describe, remember=lambda: steps.append("적기")
    )
    assert steps == ["적기", "올리기", "올리기"]


def test_failing_to_save_the_history_never_stops_the_deploy(warnings, capsys) -> None:
    """배포는 가되, 되돌릴 때가 되어서야 알지 않게 바로 알린다."""
    assert run_migrations.run(upgrade=_Upgrader([])) == 0  # DB 주소가 없어 적지 못한다
    [(level, message)] = warnings
    assert level == "warning" and "마이그레이션 이력을 남기지 못했다" in message
    assert message in capsys.readouterr().out


@pytest.mark.parametrize(
    ("in_db", "code_head", "ahead"),
    [
        ("merged", "left", True),  # 갈라졌다가 합친 뒤 — 어느 쪽에서 왔든 앞선 것이다
        ("merged", "right", True),
        ("left", "left", True),
        ("left", "merged", False),  # DB 가 뒤처졌다
        ("other", "left", False),  # 다른 갈래
        ("unknown", "left", False),  # 이력에 없는 리비전
    ],
)
def test_descend_from_follows_every_parent(in_db: str, code_head: str, ahead: bool) -> None:
    parents = {
        "root": [], "left": ["root"], "right": ["root"], "other": ["root"], "merged": ["left", "right"],
    }
    assert descend_from([in_db], code_head, parents) is ahead
