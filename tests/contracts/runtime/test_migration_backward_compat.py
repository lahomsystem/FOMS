"""마이그레이션이 옛 코드를 깨지 않는지 글자로만 본다(DB 불필요).

설계서 docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md 2.4 절.
- 기준 목록(migration_backward_compat_baseline.json)에 없는 새 파일만 검사한다.
- 통과 조건: 파일에 `# compat: old-code-safe — <까닭>` 줄.
- 새 파일은 맨 `autocommit_block(` 을 부르지 못한다. CONCURRENTLY 는 migrations.ddl_helpers 의
  `run_concurrently` / `unbounded_autocommit_block` 안에서만 쓴다(상한 · INVALID 잔해 처리가 거기 있다).
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
VERSIONS = ROOT / "migrations" / "versions"
BASELINE = Path(__file__).with_name("migration_backward_compat_baseline.json")
# 래칫: 기준 목록은 이 수를 넘기지 못한다(줄이는 것만 허용).
BASELINE_MAX = 160

COMPAT_RE = re.compile(r"^\s*#\s*compat:\s*old-code-safe\s*[—-]\s*\S+", re.M)
HELPER_CALLS = ("run_concurrently", "unbounded_autocommit_block")
CONCURRENTLY_RE = re.compile(r"\bCONCURRENTLY\b", re.I)

SQL_PATTERNS = [
    ("DROP COLUMN", re.compile(r"\bDROP\s+COLUMN\b", re.I)),
    ("DROP TABLE", re.compile(r"\bDROP\s+TABLE\b", re.I)),
    ("RENAME", re.compile(r"\bRENAME\b", re.I)),
    ("SET NOT NULL", re.compile(r"\bSET\s+NOT\s+NULL\b", re.I)),
    ("ALTER COLUMN TYPE", re.compile(r"\bALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE\b", re.I)),
]
ADD_COLUMN_RE = re.compile(r"\bADD\s+COLUMN\b", re.I)
NOT_NULL_RE = re.compile(r"\bNOT\s+NULL\b", re.I)
DEFAULT_RE = re.compile(r"\bDEFAULT\b", re.I)


def _clause_end(sql: str, start: int) -> int:
    """``start`` 부터 괄호 · 따옴표 밖의 첫 ``,`` 또는 ``;`` 자리(없으면 끝)."""
    depth, quote = 0, ""
    for i in range(start, len(sql)):
        ch = sql[i]
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch in ",;" and depth <= 0:
            return i
    return len(sql)


def add_not_null_without_default(sql: str) -> bool:
    """``ADD COLUMN`` 마디 하나라도 ``NOT NULL`` 인데 ``DEFAULT`` 가 없으면 True.

    ``ADD COLUMN c int NOT NULL DEFAULT 0`` 처럼 기본값이 있으면 옛 코드의 INSERT 도 통과하니 안전하다.
    """
    for match in ADD_COLUMN_RE.finditer(sql):
        clause = sql[match.end():_clause_end(sql, match.end())]
        if NOT_NULL_RE.search(clause) and not DEFAULT_RE.search(clause):
            return True
    return False


def _is_false(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and node.value is False


def _call_name(call: ast.Call) -> str:
    f = call.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def _column_unsafe(col: ast.Call) -> bool:
    kw = {k.arg: k.value for k in col.keywords if k.arg}
    return "nullable" in kw and _is_false(kw["nullable"]) and "server_default" not in kw


def find_violations(source: str) -> list[str]:
    """upgrade() 본문에서 옛 코드를 깨는 변경을 찾아 이름 목록으로 돌려준다."""
    tree = ast.parse(source)
    found: list[str] = []
    for fn in ast.walk(tree):
        if not (isinstance(fn, ast.FunctionDef) and fn.name == "upgrade"):
            continue
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            name = _call_name(node)
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            if name in ("drop_column", "drop_table", "rename_table"):
                found.append(name)
            elif name == "alter_column":
                if "new_column_name" in kw:
                    found.append("alter_column(new_column_name)")
                if "nullable" in kw and _is_false(kw["nullable"]):
                    found.append("alter_column(nullable=False)")
                if "type_" in kw:
                    found.append("alter_column(type_)")
            elif name == "add_column":
                for arg in list(node.args) + list(kw.values()):
                    if isinstance(arg, ast.Call) and _call_name(arg) == "Column" and _column_unsafe(arg):
                        found.append("add_column(nullable=False, server_default 없음)")
            elif name == "execute":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        for label, pat in SQL_PATTERNS:
                            if pat.search(sub.value):
                                found.append(f"execute: {label}")
                        if add_not_null_without_default(sub.value):
                            found.append("execute: ADD COLUMN NOT NULL(기본값 없음)")
    return found


def helper_problems(source: str) -> list[str]:
    """트랜잭션 밖 DDL 이 ddl_helpers 묶음을 거치는지 본다(파일 전체, downgrade 포함)."""
    calls = {_call_name(n) for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)}
    problems: list[str] = []
    if "autocommit_block" in calls:
        problems.append(
            "맨 autocommit_block() 은 쓰지 않는다 — migrations.ddl_helpers 의 run_concurrently"
            " 또는 unbounded_autocommit_block 을 쓴다"
        )
    if CONCURRENTLY_RE.search(source) and not calls.intersection(HELPER_CALLS):
        problems.append("CONCURRENTLY 는 migrations.ddl_helpers 의 run_concurrently 로 돌린다")
    return problems


def check_source(source: str) -> list[str]:
    """새 파일 한 개의 문제 목록. 비어 있으면 통과."""
    problems: list[str] = []
    violations = find_violations(source)
    if violations and not COMPAT_RE.search(source):
        problems.append(
            "옛 코드를 깨는 변경 " + ", ".join(sorted(set(violations)))
            + " — 두 번에 나눠 내거나 `# compat: old-code-safe — <까닭>` 줄을 단다"
        )
    problems.extend(helper_problems(source))
    return problems


def _baseline() -> set[str]:
    return set(json.loads(BASELINE.read_text(encoding="utf-8"))["files"])


def test_baseline_is_frozen_ratchet():
    files = json.loads(BASELINE.read_text(encoding="utf-8"))["files"]
    assert len(files) == len(set(files))
    assert len(files) <= BASELINE_MAX, "기준 목록은 늘리지 못한다 — 새 파일은 검사를 통과시켜라"


def test_new_migrations_are_backward_compatible():
    baseline = _baseline()
    bad: dict[str, list[str]] = {}
    for path in sorted(VERSIONS.glob("*.py")):
        if path.name in baseline:
            continue
        problems = check_source(path.read_text(encoding="utf-8"))
        if problems:
            bad[path.name] = problems
    assert not bad, bad


# ---- 음성 대조군: 일부러 만든 위반은 빨강, compat 줄이 있으면 초록 ----
CASES = {
    "drop_column": "op.drop_column('t', 'c')",
    "drop_table": "op.drop_table('t')",
    "rename": "op.alter_column('t', 'c', new_column_name='d')",
    "set_not_null": "op.alter_column('t', 'c', nullable=False)",
    "add_not_null_no_default": "op.add_column('t', sa.Column('c', sa.Integer(), nullable=False))",
    "alter_type": "op.alter_column('t', 'c', type_=sa.Text())",
    "sql_drop_column": "op.execute('ALTER TABLE t DROP COLUMN c')",
    "sql_set_not_null": "op.execute(sa.text('ALTER TABLE t ALTER COLUMN c SET NOT NULL'))",
    "sql_add_not_null_no_default": "op.execute('ALTER TABLE t ADD COLUMN c int NOT NULL')",
    "sql_second_clause_not_null": "op.execute('ALTER TABLE t ADD COLUMN d int DEFAULT 0, ADD COLUMN c int NOT NULL')",
    "rename_table": "op.rename_table('a', 'b')",
}


def _make(body: str, compat: bool) -> str:
    head = "# compat: old-code-safe — 옛 코드는 이 칸을 쓰지 않는다\n" if compat else ""
    return f"{head}import sqlalchemy as sa\nfrom alembic import op\n\n\ndef upgrade():\n    {body}\n\n\ndef downgrade():\n    pass\n"


@pytest.mark.parametrize("key", sorted(CASES))
def test_negative_control_violation_red_then_green(tmp_path, key):
    red = tmp_path / "red.py"
    red.write_text(_make(CASES[key], False), encoding="utf-8")
    assert check_source(red.read_text(encoding="utf-8")), key
    green = tmp_path / "green.py"
    green.write_text(_make(CASES[key], True), encoding="utf-8")
    assert check_source(green.read_text(encoding="utf-8")) == [], key


def test_safe_changes_pass(tmp_path):
    src = _make(
        "op.add_column('t', sa.Column('c', sa.Integer(), nullable=False, server_default='0'))\n"
        "    op.add_column('t', sa.Column('d', sa.Text(), nullable=True))\n"
        "    op.create_index('i', 't', ['c'])",
        False,
    )
    assert check_source(src) == []


def test_downgrade_is_not_scanned():
    src = "from alembic import op\n\ndef upgrade():\n    pass\n\ndef downgrade():\n    op.drop_column('t', 'c')\n"
    assert check_source(src) == []


def test_sql_add_not_null_with_default_is_safe():
    for sql in (
        "ALTER TABLE t ADD COLUMN c int NOT NULL DEFAULT 0",
        "ALTER TABLE t ADD COLUMN IF NOT EXISTS c numeric(10,2) NOT NULL DEFAULT 0, ADD COLUMN d text",
        "ALTER TABLE t ADD COLUMN c text NOT NULL DEFAULT 'a,b'",
    ):
        assert check_source(_make(f"op.execute({sql!r})", False)) == [], sql


def test_bare_autocommit_block_is_red_even_with_helper_import():
    body = "with op.get_context().autocommit_block():\n        op.execute('CREATE INDEX CONCURRENTLY ix ON t (c)')"
    red = "from migrations.ddl_helpers import run_concurrently\n" + _make(body, False)
    assert any("autocommit_block" in p for p in check_source(red))
    assert check_source(_make(body, True)), "compat 줄로도 맨 autocommit_block 은 풀리지 않는다"


def test_concurrently_without_helper_is_red():
    assert check_source(_make("op.execute('CREATE INDEX CONCURRENTLY ix ON t (c)')", False))


def test_helper_calls_are_green():
    for body in (
        "run_concurrently('CREATE INDEX CONCURRENTLY IF NOT EXISTS ix ON t (c)')",
        "with unbounded_autocommit_block() as bind:\n        bind.execute(sa.text('REINDEX INDEX CONCURRENTLY ix'))",
    ):
        src = "from migrations.ddl_helpers import run_concurrently, unbounded_autocommit_block\n" + _make(body, False)
        assert check_source(src) == [], body
