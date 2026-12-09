"""운영 읽기 전용 확인 도구(scripts/maintenance/readonly_probe.py) 물음 검사 시험.

설계서 docs/specs/2026-12-09-prod-readonly-probe_SPEC.md. DB 에는 붙지 않는다 —
글자 검사(validate_sql)와 DB 에 닿기 전에 끝나는 길(거절 · 환경변수 없음)만 본다.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "readonly_probe.py"


def _load():
    """스크립트를 경로로 직접 불러온다(scripts 는 패키지가 아니다)."""
    spec = importlib.util.spec_from_file_location("readonly_probe_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = _load()


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "  select count(*) from orders;  ",
        "SELECT created_at, updated_at, do_not_call FROM orders WHERE status = 'done'",
        "WITH t AS (SELECT id FROM orders) SELECT * FROM t",
        "with t as (select 1) select * from t",
        "EXPLAIN SELECT * FROM orders",
        "explain (format json) select 1",
    ],
)
def test_validate_sql_accepts_read_only(sql: str) -> None:
    """읽기 물음은 통과한다(사유 None)."""
    assert PROBE.validate_sql(sql) is None


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        ";",
        "INSERT INTO orders VALUES (1)",
        "UPDATE orders SET status = 'x'",
        "DELETE FROM orders",
        "delete from orders where id = 1",
        "SELECT 1; SELECT 2",
        "SELECT 1;;",
        "SELECT 1 -- 주석",
        "SELECT /* 주석 */ 1",
        "EXPLAIN ANALYZE SELECT 1",
        "explain analyse select 1",
        "EXPLAIN (ANALYZE, BUFFERS) SELECT 1",
        "SELECT set_config('role', 'postgres', false)",
        "SELECT SET_CONFIG('role', 'x', true)",
        "SELECT 1 WHERE reset_x IS NULL OR true; RESET ROLE",
        "RESET ROLE",
        "SET ROLE postgres",
        "SELECT 1 FROM t WHERE set  session = 1",
        "SELECT dblink('x', 'select 1')",
        "SELECT dblink_exec('x', 'select 1')",
        "SELECT lo_import('/etc/passwd')",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_terminate_backend(1)",
        "SELECT pg_cancel_backend(1)",
        "COPY orders TO STDOUT",
        "SELECT 1 FROM t FOR UPDATE",
        "WITH x AS (DELETE FROM t RETURNING *) SELECT * FROM x",
        "MERGE INTO t USING s ON true WHEN MATCHED THEN DELETE",
        "TRUNCATE orders",
        "ALTER TABLE orders ADD COLUMN x int",
        "CREATE TABLE x (id int)",
        "DROP TABLE orders",
        "GRANT ALL ON orders TO PUBLIC",
        "REVOKE ALL ON orders FROM PUBLIC",
        "CALL p()",
        "DO $$ BEGIN END $$",
        "VACUUM orders",
        "SELECT 1 FROM t LOCK",
        "NOTIFY ch",
        "LISTEN ch",
        "SHOW ALL",
        "(SELECT 1)",
    ],
)
def test_validate_sql_rejects_everything_else(sql: str) -> None:
    """쓰기 · 두 문장 · 주석 · 역할 바꾸기 · 바깥으로 나가는 함수는 거절 사유(한 줄)를 돌려준다."""
    reason = PROBE.validate_sql(sql)
    assert reason, sql
    assert "\n" not in reason


def test_validate_sql_reason_names_the_banned_word() -> None:
    """낱말 때문에 거절하면 어느 낱말인지 사유에 적는다."""
    assert "delete" in PROBE.validate_sql("SELECT 1 FROM t WHERE x IN (DELETE)").lower()


def test_main_rejects_without_touching_db(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """거절된 물음은 접속 시도 없이 exit 2."""
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("DB 에 붙으면 안 된다")

    monkeypatch.setattr(PROBE.psycopg, "connect", boom)
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@localhost/x")
    assert PROBE.main(["--sql", "DELETE FROM orders"]) == 2
    assert "거절" in capsys.readouterr().out


def test_main_without_database_url_exits_1(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """DATABASE_URL 이 없으면 다른 곳으로 넘어가지 않고 exit 1."""
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("DB 에 붙으면 안 된다")

    monkeypatch.setattr(PROBE.psycopg, "connect", boom)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert PROBE.main(["--sql", "SELECT 1"]) == 1
    assert "DATABASE_URL" in capsys.readouterr().out


def test_database_url_rewrites_postgres_scheme(monkeypatch: pytest.MonkeyPatch) -> None:
    """postgres:// 는 postgresql:// 로 바꾼다."""
    monkeypatch.setenv("DATABASE_URL", "postgres://u@h/db")
    assert PROBE._database_url() == "postgresql://u@h/db"


def test_cell_truncates_long_values() -> None:
    """한 칸은 200자에서 잘라 …를 붙인다."""
    assert PROBE._cell("가" * 201) == "가" * 200 + "…"
    assert PROBE._cell("가" * 200) == "가" * 200
    assert PROBE._cell(None) == "NULL"


def test_script_does_not_import_the_app() -> None:
    """앱(app · foms)을 불러오지 않는다 — 알림 · 큐가 깨어나면 안 된다."""
    source = _SCRIPT.read_text(encoding="utf-8")
    for line in source.splitlines():
        stripped = line.strip()
        assert not stripped.startswith(("import app", "from app", "import foms", "from foms")), line


def test_sql_b64_is_decoded_and_checked(capsys: pytest.CaptureFixture[str]) -> None:
    """--sql-b64 는 풀어서 --sql 과 똑같이 검사한다 — 잘못된 값 · 쓰기 물음은 거절."""
    import base64

    assert PROBE.main(["--sql-b64", "@@@"]) == 2
    assert "풀 수 없습니다" in capsys.readouterr().out
    bad = base64.b64encode("DELETE FROM orders".encode()).decode()
    assert PROBE.main(["--sql-b64", bad]) == 2
    assert "거절" in capsys.readouterr().out


def test_sql_and_sql_b64_are_exclusive() -> None:
    """--sql 과 --sql-b64 는 함께 쓸 수 없다."""
    with pytest.raises(SystemExit):
        PROBE.main(["--sql", "SELECT 1", "--sql-b64", "U0VMRUNUIDE="])
