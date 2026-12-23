"""마이그레이션 시간 상한 — PG 레인 (설계서 2026-12-21 railway-risk 2.3 · 2.7).

다섯 가지를 실제 PostgreSQL 에서 잰다.

1. 잠긴 표에 ALTER 하는 마이그레이션은 ``lock_timeout``(5초) 안에 55P03 으로 끝난다.
2. 트랜잭션을 되돌리거나 ``SET LOCAL`` 뒤 커밋해도 연결 ``options`` 로 준 상한이 그대로 남는다.
3. ``ddl_helpers`` 묶음 안에서는 두 상한이 넉넉한 값(기본 30분), 나오면(오류로 나와도) 원래 값으로 돌아간다.
   상한에 걸리면 막은 pid 와 ``pg_terminate_backend`` 안내를 찍고, INVALID 잔해는 다음 시도가 지우고 다시 만든다.
4. advisory lock 을 다른 쪽이 쥐고 있으면 상한 뒤에 쥔 쪽 pid 를 찍고 실패한다.
5. 둘째 마이그레이션이 실패해도 첫째는 커밋된 채 남는다(``transaction_per_migration``).

1 · 4 · 5 는 진짜 ``migrations/env.py`` 를 거친다 — script_location 은 저장소 ``migrations`` 그대로 두고
``version_locations`` 만 시험용 리비전 폴더로 바꿔, 저장소 사슬 대신 시험 리비전을 올린다.
각 시험은 자기 전용 ``foms_test_*`` DB 를 만들고 지운다(공유 세션 DB 를 건드리지 않는다).
"""
from __future__ import annotations

import importlib.util
import textwrap
import time
import uuid
from pathlib import Path
from typing import Iterator, Optional, Union

import pytest
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import URL
from sqlalchemy.pool import NullPool

from foms.services.db_url_resolver import PG_SQLALCHEMY_DRIVER
from migrations import ddl_helpers
from tests.postgres.conftest import _raw_connect, assert_test_db_name

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENV_LOCK_ID = 782364901234567890  # migrations/env.py 의 _POSTGRES_ALEMBIC_LOCK_ID

_RUNNER_SPEC = importlib.util.spec_from_file_location(
    "run_migrations_for_pg_test", _REPO_ROOT / "tools" / "ops" / "run_migrations.py"
)
_runner = importlib.util.module_from_spec(_RUNNER_SPEC)
_RUNNER_SPEC.loader.exec_module(_runner)


@pytest.fixture
def fresh_db_url(pg_admin_url: URL, monkeypatch: pytest.MonkeyPatch) -> Iterator[URL]:
    """시험 하나 전용 throwaway DB. 상한 env 는 기본값으로 비운다.

    Yields:
        ``foms_test_migtmo_*`` 를 가리키는 SQLAlchemy URL.
    """
    for name in (
        ddl_helpers.LOCK_TIMEOUT_ENV, ddl_helpers.STATEMENT_TIMEOUT_ENV, ddl_helpers.LOCK_WAIT_ENV,
        ddl_helpers.UNBOUNDED_STATEMENT_TIMEOUT_ENV,
    ):
        monkeypatch.delenv(name, raising=False)
    db_name = assert_test_db_name(f"foms_test_migtmo_{uuid.uuid4().hex[:12]}")
    admin_dbname = pg_admin_url.database or "postgres"
    conn = _raw_connect(pg_admin_url, admin_dbname)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        conn.close()
    try:
        yield pg_admin_url.set(drivername=f"postgresql+{PG_SQLALCHEMY_DRIVER}", database=db_name)
    finally:
        assert_test_db_name(db_name)
        conn = _raw_connect(pg_admin_url, admin_dbname)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    (db_name,),
                )
                cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
        finally:
            conn.close()


def _url_str(url: URL) -> str:
    return url.render_as_string(hide_password=False)


def _plain_engine(url: URL):
    """상한 없는 보통 연결(잠금을 쥐는 쪽 · 확인용)."""
    return create_engine(url, poolclass=NullPool, connect_args={"client_encoding": "utf8"})


def _migration_engine(url: URL):
    """env.py 와 같은 connect_args 를 단 연결."""
    args = {"client_encoding": "utf8", **ddl_helpers.migration_connect_args(_url_str(url))}
    return create_engine(url, poolclass=NullPool, connect_args=args)


def _write_revisions(
    folder: Path, bodies: list[str], after: Optional[Union[str, tuple[str, ...]]] = None
) -> list[str]:
    """시험용 리비전 파일을 차례로 잇는다.

    Args:
        folder: version_locations 로 쓸 폴더.
        bodies: 리비전마다 ``upgrade()`` 몸통(들여쓰기 없는 파이썬 코드).
        after: 이미 있는 이 리비전 뒤에 잇는다(여럿이면 합치는 리비전이 된다). 없으면 맨 처음부터.

    Returns:
        만든 리비전 id 목록(앞에서부터).
    """
    folder.mkdir(parents=True, exist_ok=True)
    ids: list[str] = []
    for index, body in enumerate(bodies):
        rev = f"tmo{index}_{uuid.uuid4().hex[:8]}"
        down = repr(ids[-1] if ids else after)
        source = (
            "from alembic import op\n\n"
            f"revision = {rev!r}\ndown_revision = {down}\nbranch_labels = None\ndepends_on = None\n\n\n"
            "def upgrade():\n" + textwrap.indent(body.strip() + "\n", "    ") + "\n\n"
            "def downgrade():\n    pass\n"
        )
        (folder / f"{rev}.py").write_text(source, encoding="utf-8")
        ids.append(rev)
    return ids


def _config_for(versions: Path) -> Config:
    """진짜 migrations/env.py 를 쓰되 리비전만 시험 폴더에서 읽는 설정."""
    config = Config()
    config.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    config.set_main_option("path_separator", "os")
    config.set_main_option("version_locations", str(versions))
    return config


def _upgrade_via_env(url: URL, versions: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """진짜 migrations/env.py 로 시험 리비전을 head 까지 올린다."""
    monkeypatch.setenv("DATABASE_URL", _url_str(url))
    command.upgrade(_config_for(versions), "head")


def _show(conn, name: str) -> str:
    return conn.execute(text(f"SHOW {name}")).scalar()


def test_alter_on_locked_table_fails_with_55p03_within_lock_timeout(
    fresh_db_url: URL, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = _plain_engine(fresh_db_url)
    try:
        with plain.begin() as conn:
            conn.execute(text("CREATE TABLE locked_probe (id int)"))
        _write_revisions(tmp_path / "versions", ["op.execute('ALTER TABLE locked_probe ADD COLUMN c int')"])
        holder = plain.connect()
        holder_tx = holder.begin()
        holder.execute(text("LOCK TABLE locked_probe IN ACCESS EXCLUSIVE MODE"))
        try:
            started = time.monotonic()
            with pytest.raises(Exception) as caught:
                _upgrade_via_env(fresh_db_url, tmp_path / "versions", monkeypatch)
            elapsed = time.monotonic() - started
        finally:
            holder_tx.rollback()
            holder.close()
        assert _runner.error_code_of(caught.value) == "55P03"
        assert 4.0 <= elapsed < 9.0, f"lock_timeout 5초에 맞게 끝나지 않았다: {elapsed:.1f}초"
    finally:
        plain.dispose()


def test_options_timeouts_survive_rollback_and_set_local(fresh_db_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = _migration_engine(fresh_db_url)
    try:
        with engine.connect() as conn:
            assert (_show(conn, "lock_timeout"), _show(conn, "statement_timeout")) == ("5s", "2min")
            conn.execute(text("SET lock_timeout = '1s'"))
            conn.rollback()
            assert _show(conn, "lock_timeout") == "5s"  # 되돌린 SET 은 사라지고 options 값이 남는다
            conn.execute(text("SET LOCAL lock_timeout = '30s'"))
            conn.commit()
            assert _show(conn, "lock_timeout") == "5s"  # 한 마이그레이션의 SET LOCAL 이 뒤로 새지 않는다
    finally:
        engine.dispose()

    # 주소의 options 는 덮이지 않고 합쳐진다.
    with_opts = fresh_db_url.update_query_dict({"options": "-c work_mem=8MB"})
    engine = _migration_engine(with_opts)
    try:
        with engine.connect() as conn:
            assert (_show(conn, "work_mem"), _show(conn, "lock_timeout")) == ("8MB", "5s")
    finally:
        engine.dispose()

    # 음성 대조군: 0 이면 상한을 주지 않는다(끄는 스위치).
    monkeypatch.setenv(ddl_helpers.LOCK_TIMEOUT_ENV, "0")
    monkeypatch.setenv(ddl_helpers.STATEMENT_TIMEOUT_ENV, "0")
    assert ddl_helpers.migration_connect_args(_url_str(fresh_db_url)) == {}
    assert ddl_helpers.migration_connect_args("sqlite:///x.db") == {}


def test_unbounded_block_is_wide_inside_and_restored_after(fresh_db_url: URL) -> None:
    from alembic import op

    engine = _migration_engine(fresh_db_url)
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE TABLE idx_probe (id int)"))
            conn.commit()
            ctx = MigrationContext.configure(conn)
            with Operations.context(ctx):
                with ddl_helpers.unbounded_autocommit_block() as bind:
                    assert (_show(bind, "lock_timeout"), _show(bind, "statement_timeout")) == ("30min", "30min")
                with pytest.raises(ZeroDivisionError):
                    with ddl_helpers.unbounded_autocommit_block():
                        1 / 0
                ddl_helpers.run_concurrently("CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_idx_probe ON idx_probe (id)")
                assert op.get_bind() is not None
            assert (_show(conn, "lock_timeout"), _show(conn, "statement_timeout")) == ("5s", "2min")
            valid = conn.execute(
                text("SELECT indisvalid FROM pg_index WHERE indexrelid = 'ix_idx_probe'::regclass")
            ).scalar()
            assert valid is True
    finally:
        engine.dispose()


def test_advisory_lock_gives_up_after_cap_and_names_holder(
    fresh_db_url: URL, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = _plain_engine(fresh_db_url)
    holder = plain.connect()
    try:
        holder.execute(text("SELECT pg_advisory_lock(:id)"), {"id": _ENV_LOCK_ID})
        holder.commit()
        holder_pid = holder.execute(text("SELECT pg_backend_pid()")).scalar()

        # 도우미 직접: 가짜 시계로 600초 상한을 순식간에 넘긴다.
        fake_now = [0.0]
        with plain.connect() as waiter:
            with pytest.raises(ddl_helpers.AdvisoryLockTimeout) as caught:
                ddl_helpers.acquire_advisory_lock(
                    waiter, _ENV_LOCK_ID, wait_seconds=600,
                    sleep=lambda s: fake_now.__setitem__(0, fake_now[0] + s), clock=lambda: fake_now[0],
                )
        assert f"pid={holder_pid}" in str(caught.value)
        assert fake_now[0] >= 600

        # env.py 경유: 상한 1초면 1~3초 안에 실패한다(옛 동작은 끝없이 기다렸다).
        _write_revisions(tmp_path / "versions", ["pass"])
        monkeypatch.setenv(ddl_helpers.LOCK_WAIT_ENV, "1")
        started = time.monotonic()
        with pytest.raises(ddl_helpers.AdvisoryLockTimeout):
            _upgrade_via_env(fresh_db_url, tmp_path / "versions", monkeypatch)
        assert time.monotonic() - started < 10

        # 양성 대조군: 쥔 쪽이 놓으면 바로 올라간다.
        holder.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": _ENV_LOCK_ID})
        holder.commit()
        _upgrade_via_env(fresh_db_url, tmp_path / "versions", monkeypatch)
    finally:
        holder.close()
        plain.dispose()


def test_second_migration_failure_keeps_first_committed(
    fresh_db_url: URL, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, _second = _write_revisions(
        tmp_path / "versions",
        ["op.execute('CREATE TABLE first_ok (id int)')", "op.execute('SELECT 1 / 0')"],
    )
    with pytest.raises(Exception) as caught:
        _upgrade_via_env(fresh_db_url, tmp_path / "versions", monkeypatch)
    assert _runner.error_code_of(caught.value) == "22012"

    plain = _plain_engine(fresh_db_url)
    try:
        with plain.connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all() == [first]
            assert conn.execute(text("SELECT to_regclass('public.first_ok') IS NOT NULL")).scalar() is True
            # 실패 뒤 advisory lock 이 풀려 있어야 다음 배포가 이어 간다.
            assert conn.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": _ENV_LOCK_ID}).scalar() is True
    finally:
        plain.dispose()


def _index_valid(conn, name: str):
    """인덱스의 indisvalid (없으면 None)."""
    return conn.execute(
        text("SELECT i.indisvalid FROM pg_index i WHERE i.indexrelid = to_regclass(:n)"), {"n": name}
    ).scalar()


def _leave_invalid_index(url: URL, table: str, index: str) -> None:
    """쓰기 트랜잭션을 연 채 lock_timeout 으로 CONCURRENTLY 를 끊어 INVALID 잔해를 남긴다."""
    plain = _plain_engine(url)
    try:
        with plain.begin() as conn:
            conn.execute(text(f"CREATE TABLE {table} (id int)"))
        holder = plain.connect()
        holder_tx = holder.begin()
        holder.execute(text(f"INSERT INTO {table} VALUES (1)"))  # 열린 쓰기 트랜잭션
        try:
            with plain.connect().execution_options(isolation_level="AUTOCOMMIT") as builder:
                builder.execute(text("SET lock_timeout = '1s'"))
                with pytest.raises(Exception) as caught:
                    builder.execute(text(f"CREATE INDEX CONCURRENTLY {index} ON {table} (id)"))
                assert _runner.error_code_of(caught.value) == "55P03"
                assert _index_valid(builder, index) is False  # 잔해가 INVALID 로 남았다
        finally:
            holder_tx.rollback()
            holder.close()
    finally:
        plain.dispose()


def test_run_concurrently_rebuilds_invalid_leftover(fresh_db_url: URL) -> None:
    """INVALID 잔해가 있으면 ``IF NOT EXISTS`` 가 지나치지 않게 지우고 다시 만든다."""
    _leave_invalid_index(fresh_db_url, "inv_probe", "ix_inv_probe")
    engine = _migration_engine(fresh_db_url)
    try:
        with engine.connect() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                ddl_helpers.run_concurrently("CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_inv_probe ON inv_probe (id)")
            assert _index_valid(conn, "ix_inv_probe") is True
    finally:
        engine.dispose()


def test_unbounded_cap_off_switch_is_zero(fresh_db_url: URL, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ddl_helpers.UNBOUNDED_STATEMENT_TIMEOUT_ENV, "0")
    engine = _migration_engine(fresh_db_url)
    try:
        with engine.connect() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                with ddl_helpers.unbounded_autocommit_block() as bind:
                    assert (_show(bind, "lock_timeout"), _show(bind, "statement_timeout")) == ("0", "0")
    finally:
        engine.dispose()


def test_run_concurrently_raises_when_index_not_valid_after(fresh_db_url: URL) -> None:
    engine = _migration_engine(fresh_db_url)
    try:
        with engine.connect() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                with pytest.raises(RuntimeError, match="valid 가 아니다"):
                    ddl_helpers.run_concurrently("SELECT 1", index_name="ix_never_made")
    finally:
        engine.dispose()


def test_unbounded_cap_names_blocker_then_retry_rebuilds(
    fresh_db_url: URL, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """상한에 걸리면 막은 pid 와 끊는 법을 찍고, 다음 시도는 남은 INVALID 잔해를 지우고 다시 만든다."""
    create = "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_cap_probe ON cap_probe (id)"
    plain = _plain_engine(fresh_db_url)
    engine = _migration_engine(fresh_db_url)
    try:
        with plain.begin() as conn:
            conn.execute(text("CREATE TABLE cap_probe (id int)"))
        holder = plain.connect()
        holder_tx = holder.begin()
        holder_pid = holder.execute(text("SELECT pg_backend_pid()")).scalar()
        holder.execute(text("INSERT INTO cap_probe VALUES (1)"))  # 막은 쪽의 마지막 쿼리
        monkeypatch.setenv(ddl_helpers.UNBOUNDED_STATEMENT_TIMEOUT_ENV, "1500")
        try:
            with engine.connect() as conn, Operations.context(MigrationContext.configure(conn)):
                with pytest.raises(Exception) as caught:
                    ddl_helpers.run_concurrently(create)
                assert _runner.error_code_of(caught.value) in ("55P03", "57014")
                assert _index_valid(conn, "ix_cap_probe") is False
        finally:
            holder_tx.rollback()
            holder.close()
        out = capsys.readouterr().out
        assert f"pid={holder_pid}" in out and f"SELECT pg_terminate_backend({holder_pid})" in out
        assert "INSERT INTO cap_probe" in out  # 막은 쪽 마지막 쿼리 앞부분을 보여 준다
        with engine.connect() as conn, Operations.context(MigrationContext.configure(conn)):
            ddl_helpers.run_concurrently(create)
            assert _index_valid(conn, "ix_cap_probe") is True
            assert (_show(conn, "lock_timeout"), _show(conn, "statement_timeout")) == ("5s", "2min")
    finally:
        engine.dispose()
        plain.dispose()
