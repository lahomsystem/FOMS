"""시험용 도우미 — 얇게 읽어야 하는 SELECT 가 정해 둔 칸만, 정해 둔 값만 받아 오는지 맞대 본다.

예전에는 "문서를 통째로 싣는 위험한 꼴"을 정규식으로 골라냈다(골라내기 목록). 그 방식은 새 꼴
(빈 경로 바인드 · ``to_jsonb(orders)`` · 표 이름 없는 칸 · ``orders.*`` …)이 나올 때마다 뚫렸다.
이제는 거꾸로, 허락한 것만 통과시킨다.

1. 칸 목록: SELECT 와 FROM 사이 맨 바깥 칸들이 정해 둔 글자와 정확히 같아야 한다(:func:`select_list`).
2. 바인드 값: 칸 목록 안에 든 바인드 자리(경로 이름 등)의 값이 정해 둔 값과 정확히 같아야 한다.
3. 받은 칸: DB 가 실제로 돌려준 칸 이름 · 칸 수가 정해 둔 것과 같아야 한다(``cursor.description``).
4. 받은 값: 같은 SQL 을 같은 연결에서 한 번 더 돌려 받은 줄을 시험이 기대한 줄과 맞대 볼 수 있다
   (:attr:`Read.rows`). 경로가 바뀌거나 통째 문서가 다른 이름으로 실려 와도 값이 달라 걸린다.

:func:`whole_document_refs` 는 "이 읽기는 줄째(문서 통째) 읽는다"를 확인하는 쪽에만 쓴다.
"통째가 아니다"는 위 허용 목록으로만 판정한다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from sqlalchemy import event

_REF = re.compile(r"\b\w+\.structured_data\b", re.IGNORECASE)
_PATH_AFTER = re.compile(r"\s*(->>?|#>>?)\s*(.{0,12})", re.DOTALL)
_SQLITE_EXTRACT_BEFORE = re.compile(r"JSON_EXTRACT\(\s*$", re.IGNORECASE)
_SQLITE_ROOT_AFTER = re.compile(r"\s*,\s*'\$'\s*\)")
_NAMED_BIND = re.compile(r"%\((\w+)\)s")


@dataclass
class Read:
    """나간 SQL 한 번 — 글 · 바인드 값 · DB 가 돌려준 칸 이름과 줄(SELECT 일 때만)."""

    sql: str
    params: Any
    names: list[str] | None
    rows: list[tuple] | None = field(default=None)
    rowcount: int = -1


def capture_reads(engine: Any, call: Callable[[], Any]) -> tuple[Any, list[Read]]:
    """``call()`` 동안 나간 SQL 을 모두 모은다. SELECT 는 같은 연결에서 한 번 더 돌려 받은 줄까지 담는다.

    다시 돌리는 건 DBAPI 커서로 직접 하므로 SQLAlchemy 이벤트가 또 불리지 않고, 같은 거래 안이라
    시험이 넣고 아직 확정하지 않은 줄도 똑같이 보인다.

    Returns:
        (``call()`` 의 반환값, :class:`Read` 목록).
    """
    reads: list[Read] = []

    def after(conn, cursor, statement, parameters, context, executemany):
        names = [d[0] for d in cursor.description] if cursor.description else None
        read = Read(statement, parameters, names, rowcount=cursor.rowcount)
        if names is not None and not executemany:
            again = conn.connection.cursor()
            try:
                again.execute(statement, parameters)
                read.rows = [tuple(r) for r in again.fetchall()]
            finally:
                again.close()
        reads.append(read)

    event.listen(engine, "after_cursor_execute", after)
    try:
        result = call()
    finally:
        event.remove(engine, "after_cursor_execute", after)
    return result, reads


def _split_top(text: str, sep: str = ",") -> list[str]:
    """괄호 · 따옴표 바깥의 ``sep`` 로만 자른다."""
    parts, depth, quote, cur = [], 0, None, []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur))
    return parts


def select_list(sql: str) -> list[str]:
    """맨 바깥 SELECT 의 칸 목록(공백은 한 칸으로)을 돌려준다. 괄호 안 하위 SELECT 는 건너뛴다."""
    text = " ".join(sql.split())
    if not text.upper().startswith("SELECT "):
        raise AssertionError(f"SELECT 로 시작하지 않는다: {text[:80]}")
    depth, quote, i = 0, None, len("SELECT ")
    while i < len(text):
        ch = text[i]
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and text[i:i + 6].upper() == " FROM ":
            return [p.strip() for p in _split_top(text[len("SELECT "):i])]
        i += 1
    raise AssertionError(f"맨 바깥 FROM 을 못 찾았다: {text[:120]}")


def from_subquery_select_list(sql: str) -> list[str]:
    """맨 바깥 FROM 바로 뒤가 ``(SELECT …)`` 하위 질의면 그 칸 목록을 돌려준다(없으면 오류)."""
    text = " ".join(sql.split())
    outer = ", ".join(select_list(text))
    rest = text[len("SELECT ") + len(outer):].lstrip()
    if not rest.upper().startswith("FROM (SELECT "):
        raise AssertionError(f"FROM 뒤가 하위 질의가 아니다: {rest[:80]}")
    depth = 0
    for i, ch in enumerate(rest[len("FROM "):], start=len("FROM ")):
        depth += 1 if ch == "(" else -1 if ch == ")" else 0
        if depth == 0:
            return select_list(rest[len("FROM ") + 1:i])
    raise AssertionError("하위 질의 괄호가 닫히지 않았다")


def select_bind_values(read: Read) -> list[Any]:
    """칸 목록 안에 든 바인드 자리의 값을 나온 차례대로 돌려준다(이름 바인드 · ``?`` 바인드 모두)."""
    cols = ", ".join(select_list(read.sql))
    if isinstance(read.params, dict):
        return [read.params[name] for name in _NAMED_BIND.findall(cols)]
    return list((read.params or ())[: cols.count("?")])


def assert_thin_read(read: Read, *, columns: list[str], binds: list[Any], names: list[str]) -> None:
    """얇은 읽기 허용 목록 — 칸 목록 글자 · 칸 안 바인드 값 · 돌려받은 칸 이름이 모두 정해 둔 그대로다."""
    got = select_list(read.sql)
    assert got == columns, f"칸 목록이 다르다\n  받음: {got}\n  기대: {columns}"
    assert select_bind_values(read) == binds, (select_bind_values(read), binds)
    assert read.names == names, (read.names, names)
    assert read.rows is not None and all(len(r) == len(names) for r in read.rows)


def whole_document_refs(sql: str) -> list[str]:
    """``sql`` 안에서 문서를 통째로 읽는 칸 참조를 앞뒤 글과 함께 돌려준다(없으면 빈 목록).

    "이 읽기는 줄째 읽는다"를 확인하는 쪽에만 쓴다. 이 목록이 비었다고 얇은 읽기라고 판정하지 않는다
    (골라내기 방식이라 새 꼴을 못 본다) — 얇은 읽기 판정은 :func:`assert_thin_read` 로 한다.
    """
    found: list[str] = []
    for m in _REF.finditer(sql):
        after = sql[m.end():]
        before = sql[:m.start()]
        path = _PATH_AFTER.match(after)
        if path:
            if path.group(1).startswith("#>") and path.group(2).startswith("'{}'"):
                found.append(sql[max(0, m.start() - 40):m.end() + 40])
            continue
        if _SQLITE_EXTRACT_BEFORE.search(before) and not _SQLITE_ROOT_AFTER.match(after):
            continue
        found.append(sql[max(0, m.start() - 40):m.end() + 40])
    return found


def self_check() -> None:
    """도우미 자체 확인 — 허용 목록은 정해 둔 칸만 통과시키고, 통째 문서를 어떤 꼴로 실어도 막는다."""
    allowed = ["orders.id", "(orders.structured_data -> %(a)s) -> %(b)s AS x"]
    good = Read("SELECT orders.id, (orders.structured_data -> %(a)s) -> %(b)s AS x FROM orders WHERE orders.id = 1",
                {"a": "shipment", "b": "as_log"}, ["id", "x"], [(1, [])])
    assert_thin_read(good, columns=allowed, binds=["shipment", "as_log"], names=["id", "x"])
    extra = ", ".join(allowed)
    bad_sql = [  # 검토 일꾼이 찾은 꼴 아홉 + 예전 꼴
        f"SELECT {extra}, orders.structured_data #> %(p)s AS full FROM orders",
        f"SELECT {extra}, orders.structured_data #> '{{ }}' AS full FROM orders",
        f"SELECT {extra}, orders.structured_data #> CAST('{{}}' AS TEXT[]) AS full FROM orders",
        f"SELECT {extra}, to_jsonb(orders) AS full FROM orders",
        f"SELECT {extra}, row_to_json(o) AS full FROM orders AS o",
        f"SELECT {extra}, orders.* FROM orders",
        f"SELECT {extra}, structured_data FROM orders",
        f"SELECT {extra}, orders.\"structured_data\" FROM orders",
        "SELECT orders.id, (orders.structured_data -> %(a)s) AS x FROM orders",
        "SELECT orders.id, coalesce(orders.structured_data, orders.structured_data) AS x FROM orders",
    ]
    for sql in bad_sql:
        try:
            assert_thin_read(Read(sql, {"a": "shipment", "b": "as_log", "p": []}, ["id", "x"], [(1, [])]),
                             columns=allowed, binds=["shipment", "as_log"], names=["id", "x"])
        except AssertionError:
            continue
        raise AssertionError(f"허용 목록이 못 막았다: {sql}")
    wrong_bind = Read(good.sql, {"a": "shipment", "b": "x"}, ["id", "x"], [(1, [])])
    wrong_names = Read(good.sql, good.params, ["id", "x", "full"], [(1, [], {})])
    for read in (wrong_bind, wrong_names):
        try:
            assert_thin_read(read, columns=allowed, binds=["shipment", "as_log"], names=["id", "x"])
        except AssertionError:
            continue
        raise AssertionError(f"허용 목록이 못 막았다: {read}")
    assert whole_document_refs("SELECT orders.id, orders.structured_data AS sd FROM orders")
    assert select_list("SELECT a, (SELECT b FROM c) AS d, 'x, FROM y' AS e FROM orders") == [
        "a", "(SELECT b FROM c) AS d", "'x, FROM y' AS e"]
