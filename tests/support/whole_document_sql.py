"""시험용 도우미 — 나간 SQL 이 주문 문서(``structured_data``)를 통째로 싣는 자리를 찾는다.

``orders.structured_data AS orders_structured_data`` 글자만 찾으면, 같은 문서를 다른 이름으로 붙이거나
(``AS customer_branch``) 함수로 감싸 실어도(``coalesce(orders.structured_data, …)``) 못 본다.
그래서 이름 · 감싼 함수와 상관없이, 칸 참조 바로 뒤에 경로(``->`` · ``->>`` · ``#>`` · ``#>>``)가 붙지 않은
자리를 모두 통째 읽기로 센다. 빈 경로(``#> '{}'``)도 문서 통째라 통째 읽기로 센다.
SQLite 는 경로 읽기가 ``JSON_EXTRACT(orders.structured_data, ?)`` 꼴이라 그 꼴만 경로 읽기로 본다
(경로가 ``'$'`` 면 통째).
"""

from __future__ import annotations

import re

_REF = re.compile(r"\b\w+\.structured_data\b", re.IGNORECASE)
_PATH_AFTER = re.compile(r"\s*(->>?|#>>?)\s*(.{0,12})", re.DOTALL)
_SQLITE_EXTRACT_BEFORE = re.compile(r"JSON_EXTRACT\(\s*$", re.IGNORECASE)
_SQLITE_ROOT_AFTER = re.compile(r"\s*,\s*'\$'\s*\)")


def whole_document_refs(sql: str) -> list[str]:
    """``sql`` 안에서 문서를 통째로 읽는 칸 참조를 앞뒤 글과 함께 돌려준다(없으면 빈 목록)."""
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
    """도우미 자체 확인 — 경로 읽기는 통과, 이름 · 함수 · 빈 경로로 감싼 통째 읽기는 모두 잡는다."""
    ok = [
        "SELECT orders.id, (orders.structured_data -> %(a)s) -> %(b)s AS x FROM orders",
        "SELECT orders.id, orders.structured_data ->> 'k' FROM orders",
        "SELECT orders.id, JSON_QUOTE(JSON_EXTRACT(orders.structured_data, ?)) AS x FROM orders",
        "SELECT orders.id FROM orders WHERE (orders.structured_data -> 'a') @> '[]'",
    ]
    bad = [
        "SELECT orders.id, orders.structured_data AS orders_structured_data FROM orders",
        "SELECT orders.id, orders.structured_data AS customer_branch FROM orders",
        "SELECT orders.id, coalesce(orders.structured_data, orders.structured_data) AS full FROM orders",
        "SELECT orders.id, CAST(orders.structured_data AS TEXT) FROM orders",
        "SELECT orders.id, orders.structured_data #> '{}'::text[] AS sd FROM orders",
        "SELECT orders.id, JSON_EXTRACT(orders.structured_data, '$') FROM orders",
        "SELECT orders_1.id, orders_1.structured_data FROM orders AS orders_1",
    ]
    for sql in ok:
        assert whole_document_refs(sql) == [], sql
    for sql in bad:
        assert whole_document_refs(sql), sql
