"""시험용 질의 수 세기 도우미 — 여러 시험 파일에 똑같이 복사돼 있던 `_count_queries` 를 한 곳에 모았다."""

from __future__ import annotations

from typing import Any, Callable

from sqlalchemy import event


def count_queries(fn: Callable[[], Any]) -> tuple[Any, int]:
    """`fn()` 을 한 번 부르는 동안 엔진이 낸 SQL 문장 수를 센다.

    Args:
        fn: 인자 없이 부르는 함수.
    Returns:
        (fn 의 반환값, 센 질의 수).
    """
    from db import engine

    seen = {"n": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["n"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, seen["n"]


def count_queries_only(fn: Callable[[], Any]) -> int:
    """`fn()` 을 한 번 부르는 동안 엔진이 낸 SQL 문장 수만 돌려준다(반환값은 버린다)."""
    from db import engine

    n = {"q": 0}

    def _before(*_a, **_k):
        n["q"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return n["q"]
