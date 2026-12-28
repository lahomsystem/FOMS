"""운영 DB 읽기 전용 확인 도구 (설계서 docs/specs/2026-12-09-prod-readonly-probe_SPEC.md).

사용(railway ssh 는 따옴표를 한 겹 벗겨 원격 셸에 넘긴다 — 원격용 따옴표를 한 겹 더 싼다):
    ``railway ssh -- python scripts/maintenance/readonly_probe.py --sql "'SELECT count(*) FROM orders'"``
글자 값('완료' 같은 홑따옴표)이 든 물음은 base64 로 바꿔 보낸다:
    ``railway ssh -- python scripts/maintenance/readonly_probe.py --sql-b64 <base64>``

- 받는 물음은 SELECT · WITH · EXPLAIN(ANALYZE 없이) 으로 시작하는 한 문장뿐이다.
- 물음을 돌리기 전에 글자를 검사하고(``validate_sql``), 돌릴 때는 DB 쪽 안전장치를 겹겹이 건다.
  읽기 전용 거래 → ``SET LOCAL ROLE foms_ro``(SELECT 권한만 있는 역할) → 15초 제한 → 늘 ROLLBACK.
- 앱(``app.py`` · ``foms`` 패키지)을 불러오지 않는다. 알림 · 큐 · 바깥 API 가 깨어날 일이 없다.
- 종료 코드: 0 정상 · 1 DB 오류 · 2 물음 거절 또는 ``foms_ro`` 역할 없음.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import os
import re
import sys

import psycopg

#: 한 번에 보여 줄 줄 수와 한 칸 글자 수의 상한.
MAX_ROWS = 200
MAX_CELL_CHARS = 200

#: 물음이 이 낱말로 시작해야 한다.
_ALLOWED_FIRST_WORDS = frozenset({"select", "with", "explain"})

#: 물음 어디에든 들어 있으면 거절하는 낱말(낱말 경계 기준, 대소문자 무시).
#: 이름이 이어지는 것(dblink_exec · lo_import · pg_read_file …)은 앞부분만 맞아도 거절한다.
_FORBIDDEN_RE = re.compile(
    r"\b(?:"
    r"set_config|reset|set\s+(?:local\s+)?(?:role|session)"
    r"|dblink\w*|lo_\w*|pg_read\w*|pg_terminate\w*|pg_cancel\w*"
    r"|copy|insert|update|delete|merge|truncate|alter|create|drop|grant|revoke"
    r"|call|do|vacuum|lock|notify|listen"
    r")\b",
    re.IGNORECASE,
)
_FIRST_WORD_RE = re.compile(r"[A-Za-z_]+")
_ANALYZE_RE = re.compile(r"\banaly[sz]e\b", re.IGNORECASE)


def validate_sql(sql: str) -> str | None:
    """물음을 돌려도 되는지 글자만 보고 가린다(DB 에 붙지 않는 순수 함수).

    파라미터:
        sql: ``--sql`` 로 받은 물음.
    반환: 거절 사유(한 줄 한글). 통과하면 None.
    """
    text = (sql or "").strip()
    if text.endswith(";"):
        text = text[:-1].rstrip()
    if not text:
        return "물음이 비어 있습니다."
    if ";" in text:
        return "물음은 한 문장만 보낼 수 있습니다(세미콜론이 안에 있습니다)."
    if "--" in text or "/*" in text:
        return "물음 안에 주석(-- 또는 /*)을 넣을 수 없습니다."
    first = _FIRST_WORD_RE.match(text)
    word = first.group(0).lower() if first else ""
    if word not in _ALLOWED_FIRST_WORDS:
        return "SELECT · WITH · EXPLAIN 으로 시작하는 물음만 보낼 수 있습니다."
    if word == "explain" and _ANALYZE_RE.search(text):
        return "EXPLAIN ANALYZE 는 물음을 실제로 돌리므로 보낼 수 없습니다."
    banned = _FORBIDDEN_RE.search(text)
    if banned:
        shown = re.sub(r"\s+", " ", banned.group(0)).lower()
        return f"쓸 수 없는 낱말이 들어 있습니다: {shown}"
    return None


def _database_url() -> str | None:
    """환경변수 DATABASE_URL 을 psycopg 가 읽는 모양으로 돌려준다."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return None
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def _cell(value: object) -> str:
    """한 칸을 글자로 바꾸고 200자를 넘으면 잘라 …를 붙인다."""
    text = "NULL" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ")
    if len(text) > MAX_CELL_CHARS:
        return text[:MAX_CELL_CHARS] + "…"
    return text


def _print_result(cur: psycopg.Cursor) -> None:
    """열 이름 머리 줄과 최대 200줄을 찍는다."""
    if cur.description is None:
        print("(결과 없음)")
        return
    print(" | ".join(col.name for col in cur.description))
    rows = cur.fetchmany(MAX_ROWS + 1)
    for row in rows[:MAX_ROWS]:
        print(" | ".join(_cell(v) for v in row))
    if len(rows) > MAX_ROWS:
        print(f"({MAX_ROWS}줄에서 끊음)")


def run_probe(sql: str, url: str) -> int:
    """읽기 전용 거래 안에서 물음을 돌리고 결과를 찍는다. 거래는 늘 되돌린다.

    반환: 종료 코드(0 정상 · 1 DB 오류 · 2 foms_ro 역할 없음).
    """
    conn = psycopg.connect(url, connect_timeout=10)  # autocommit 은 꺼진 채(기본값)
    try:
        conn.read_only = True  # 첫 쿼리 전에 두면 거래가 BEGIN READ ONLY 로 시작한다
        cur = conn.cursor()
        cur.execute("SET TRANSACTION READ ONLY")
        try:
            cur.execute("SET LOCAL ROLE foms_ro")
        except psycopg.Error:
            conn.rollback()
            print("foms_ro 역할이 없습니다 — 설계서 2.1 SQL 을 먼저 돌리세요")
            return 2
        cur.execute("SET LOCAL statement_timeout = '15s'")
        cur.execute(sql)
        _print_result(cur)
        return 0
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()


def main(argv: list[str] | None = None) -> int:
    """인자를 읽고 물음을 검사한 뒤 돌린다."""
    parser = argparse.ArgumentParser(description="운영 DB 읽기 전용 확인(SELECT · WITH · EXPLAIN 한 문장)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sql", help="돌릴 물음 한 문장")
    source.add_argument("--sql-b64", help="돌릴 물음 한 문장을 UTF-8 base64 로 바꾼 것(글자 값이 든 물음용)")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.sql_b64 is not None:
        try:
            args.sql = base64.b64decode(args.sql_b64, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            print("거절: --sql-b64 값을 풀 수 없습니다(UTF-8 base64 여야 합니다).")
            return 2
    reason = validate_sql(args.sql)
    if reason:
        print(f"거절: {reason}")
        return 2
    url = _database_url()
    if not url:
        print("오류: DATABASE_URL 환경변수가 없습니다.")
        return 1
    sql = args.sql.strip()
    if sql.endswith(";"):
        sql = sql[:-1].rstrip()
    try:
        return run_probe(sql, url)
    except psycopg.Error as exc:
        message = (str(exc).strip().splitlines() or [""])[0]
        print(f"DB 오류 {type(exc).__name__}: {message}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
