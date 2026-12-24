"""U15 새 낱말 세기 — 화면에 처음 쓰려는 낱말이 직원 글에 몇 번 나오는지 센다(설계서 [H2]).

    python tools/qa/word_usage.py "<낱말>" ["<낱말>" ...]

센 곳: DATABASE_URL(로컬 · 스테이징)의 글 칸 — 주문 메모 · 지역 메모 · 도면 요청 · 도면 전달 · 변경 사유 · 시공 완료 메모 ·
AS 완료 메모 · 견적 메모 · 직원 채팅. 글 내용은 읽어 오지 않고 SQL 로 센 숫자만 받는다.
셀 글이 하나도 없으면(⑩ 로컬 실측: 거의 비어 있음) "사장님 글 장부(`tools/harness/order_ledger.py` 로 읽는 owner 줄)와
`docs/harness/policy/ui_words.json` 에 있는 낱말인지"로 내려가고, 그렇게 내려갔다고 출력에 밝힌다.

운영은 읽지 않는다. 접속 주소가 운영으로 보이거나 어디 것인지 모르는 바깥 서버면 거부한다(끝 코드 3).
`tools/ops/cs_agent_knowledge.py` 의 `target_environment` 와 같은 생각으로, 막는 쪽으로 닫는다.

끝 코드: 0 셈을 마침(0번이어도 0) · 2 쓰임 오류 · 3 운영으로 보여 거부.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for _p in (str(REPO), str(REPO / "tools" / "harness"), str(REPO / "tools" / "qa")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import order_ledger as ol  # noqa: E402
import ui_words_check as uw  # noqa: E402

DEFAULT_URL = "postgresql://postgres:lahom@localhost/furniture_orders"  # db.py 와 같은 처음 값(내 컴퓨터)
LOOPBACK = ("localhost", "127.0.0.1", "::1", "")
# (표, 칸, 사람이 읽는 이름). 직원이 손으로 쓰는 글 칸만. 없는 표 · 칸은 건너뛰고 출력에 적는다.
SOURCES = (
    ("chat_messages", "content", "직원 채팅"),
    ("orders", "notes", "주문 메모"),
    ("orders", "regional_memo", "지역 메모"),
    ("drawing_revision_requests", "note", "도면 수정 요청"),
    ("drawing_revisions", "note", "도면 전달 메모"),
    ("order_change_reasons", "reason_note", "변경 사유"),
    ("order_construction_attempts", "completion_note", "시공 완료 메모"),
    ("order_as_cycles", "completion_note", "AS 완료 메모"),
    ("order_estimates", "notes", "견적 메모"),
)
OK, USAGE, REFUSED = 0, 2, 3


class Refused(Exception):
    """운영으로 보이거나 어디 것인지 몰라 읽지 않는다."""


def classify(url: str, env: dict[str, str] | None = None) -> tuple[str, str]:
    """접속 주소가 어디 것인지 (구분, 까닭). 구분: local · staging · production · unknown-remote.

    운영 표지가 하나라도 있으면 운영이다(`RAILWAY_PROJECT_NAME` 이 -PRODUCTION · `FOMS_ENV` 가 production ·
    주소 글자에 prod). sqlite 파일은 서버가 아니라 local. 이 컴퓨터 주소는 local. Railway 스테이징 컨테이너
    (`-DEV` 프로젝트 + 서비스 표지)는 staging. 그 밖의 바깥 서버는 운영 터널일 수 있어 unknown-remote.
    """
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import ArgumentError

    env = os.environ if env is None else env
    project = (env.get("RAILWAY_PROJECT_NAME") or "").strip().upper()
    if project.endswith("-PRODUCTION") or (env.get("FOMS_ENV") or "").strip().lower() == "production":
        return "production", "환경 표지가 운영입니다"
    try:
        u = make_url(url)
    except ArgumentError:
        return "unknown-remote", "접속 주소를 읽지 못했습니다"
    if u.get_backend_name() == "sqlite":
        return "local", "sqlite 파일"
    host = (u.host or "").lower()
    if "prod" in host or "prod" in (u.database or "").lower():
        return "production", "주소에 prod 가 들어 있습니다"
    if host in LOOPBACK:
        return "local", "이 컴퓨터 주소"
    if project.endswith("-DEV") and (env.get("RAILWAY_SERVICE_ID") or "").strip():
        return "staging", "Railway 스테이징 컨테이너"
    return "unknown-remote", f"바깥 서버({host})라 운영이 아니라는 표지가 없습니다"


def open_engine(url: str) -> Any:
    """읽기 전용으로 쓸 엔진(PG 는 연결마다 읽기 전용 거래로 연다)."""
    from foms.services.db_url_resolver import sqlalchemy_url
    from sqlalchemy import create_engine

    return create_engine(sqlalchemy_url(url), connect_args={"connect_timeout": 5} if url.startswith("postgres") else {})


def count_cell(conn: Any, table: str, column: str, words: list[str]) -> dict[str, Any]:
    """글 칸 하나: 글이 든 칸 수와 낱말마다 나온 횟수. 내용은 가져오지 않는다. 없는 표 · 칸이면 {'missing': True}."""
    from sqlalchemy import inspect, text

    insp = inspect(conn)
    if table not in insp.get_table_names() or column not in {c["name"] for c in insp.get_columns(table)}:
        return {"missing": True}
    q, t = f'"{column}"', f'"{table}"'
    filled = conn.execute(text(f"SELECT COUNT(*) FROM {t} WHERE {q} IS NOT NULL AND TRIM({q}) <> ''")).scalar() or 0
    hits = {}
    for w in words:
        sql = (f"SELECT COALESCE(SUM((LENGTH({q}) - LENGTH(REPLACE({q}, :w, ''))) / LENGTH(:w)), 0) "
               f"FROM {t} WHERE {q} IS NOT NULL")
        hits[w] = int(conn.execute(text(sql), {"w": w}).scalar() or 0)
    return {"missing": False, "filled": int(filled), "hits": hits}


def count_db(url: str, words: list[str]) -> list[dict[str, Any]]:
    """모든 글 칸을 센다. 칸마다 {'name', 'table', 'column', ...count_cell}."""
    eng = open_engine(url)
    rows: list[dict[str, Any]] = []
    try:
        with eng.connect() as conn:
            if conn.dialect.name == "postgresql":
                from sqlalchemy import text
                conn.execute(text("SET TRANSACTION READ ONLY"))
            for table, column, name in SOURCES:
                rows.append({"name": name, "table": table, "column": column, **count_cell(conn, table, column, words)})
    finally:
        eng.dispose()
    return rows


def owner_texts() -> tuple[list[str], int]:
    """사장님 글 장부의 owner 줄에서 사장님이 쓴 글(prompt 글 · answer 고른 값)과 못 읽은 파일 수."""
    root = ol.tasks_root() / "_sessions"
    texts: list[str] = []
    broken = 0
    for f in sorted(root.glob("*/owner.jsonl")) if root.is_dir() else []:
        try:
            rows = ol.read(f)
        except ol.LedgerError:
            broken += 1
            continue
        for r in rows:
            if r.get("k") == "prompt":
                texts.append(str(r.get("text") or ""))
            elif r.get("k") == "answer":
                picked = r.get("picked")
                texts.append(" ".join(map(str, picked)) if isinstance(picked, list) else str(picked or ""))
    return texts, broken


def ui_words_status(word: str) -> str:
    """`ui_words.json` 에서 이 낱말이 어떤 자리인지 한 줄."""
    data = uw.load_words()
    for w in data.get("words", []):
        if uw.term_hits(word, w["term"]) or word in w["term"]:
            return f"쓰지 않을 낱말 목록에 있습니다('{w['term']}' → 바꿀 말: {w['use']})"
        if word in w.get("use", ""):
            return f"쓰지 않을 낱말의 '바꿀 말'로 적혀 있습니다('{w['term']}' → {w['use']})"
    return "쓰지 않을 낱말 목록에 없습니다"


def fallback(words: list[str]) -> list[str]:
    """DB 에 직원 글이 없을 때: 사장님 글 장부 · ui_words.json 으로 내려간 결과 줄들."""
    texts, broken = owner_texts()
    out = [f"  사장님 글 장부(owner 줄): 글 {len(texts)}개" + (f" · 못 읽은 파일 {broken}개" if broken else "")]
    for w in words:
        n = sum(t.count(w) for t in texts)
        out.append(f"  '{w}': 사장님 글 장부에 {n}번 · ui_words.json 에서 {ui_words_status(w)}")
    return out


def report(url_kind: str, rows: list[dict[str, Any]], words: list[str]) -> list[str]:
    """셈 결과를 사람이 읽는 줄들로."""
    lines = [f"DB 구분: {url_kind} — 운영은 읽지 않습니다"]
    seen = [r for r in rows if not r["missing"]]
    for r in rows:
        if r["missing"]:
            lines.append(f"  - {r['name']}({r['table']}.{r['column']}): 이 DB 에 없는 표 · 칸")
        else:
            total = ", ".join(f"'{w}' {r['hits'][w]}번" for w in words)
            lines.append(f"  - {r['name']}({r['table']}.{r['column']}): 글이 든 칸 {r['filled']}개 · {total}")
    filled = sum(r["filled"] for r in seen)
    lines.append(f"직원 글이 든 칸 모두 {filled}개")
    for w in words:
        n = sum(r["hits"][w] for r in seen)
        lines.append(f"'{w}': DB 직원 글에 {n}번" + (" → 처음 쓰는 낱말(사장님께 모아서 한 번 여쭐 후보)" if n == 0 and filled else ""))
    if filled == 0:
        lines.append("※ 직원 글이 하나도 없어 셈이 의미 없습니다. 사장님 글 장부와 ui_words.json 으로 내려가 봅니다.")
        lines += fallback(words)
    return lines


def run(words: list[str], url: str, env: dict[str, str] | None = None) -> tuple[int, list[str]]:
    """낱말을 센다. (끝 코드, 출력 줄들)."""
    kind, why = classify(url, env)
    if kind not in ("local", "staging"):
        return REFUSED, [f"거부: 접속 주소가 {kind} 로 보입니다({why}). 운영과 바깥 서버는 읽지 않습니다."]
    try:
        rows = count_db(url, words)
    except Exception as exc:  # noqa: BLE001 — DB 가 꺼져 있어도 장부 쪽으로는 내려간다
        return OK, [f"DB 구분: {kind} — 접속하지 못했습니다({type(exc).__name__}). 직원 글 셈은 못 했습니다.",
                    "※ DB 를 못 읽어 사장님 글 장부와 ui_words.json 으로 내려갑니다."] + fallback(words)
    return OK, report(f"{kind}({why})", rows, words)


def main(argv: list[str] | None = None) -> int:
    """진입점."""
    ap = argparse.ArgumentParser(description="화면에 쓰려는 낱말이 직원 글에 몇 번 나오는지 센다.")
    ap.add_argument("words", nargs="+", help="셀 낱말")
    a = ap.parse_args(argv)
    words = [w.strip() for w in a.words if w.strip()]
    if not words:
        print("낱말이 비었습니다", file=sys.stderr)
        return USAGE
    code, lines = run(words, os.environ.get("DATABASE_URL") or DEFAULT_URL)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        _s.reconfigure(encoding="utf-8")
    raise SystemExit(main())
