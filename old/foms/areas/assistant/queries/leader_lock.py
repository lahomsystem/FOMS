"""감시 루프의 대표 잠금에 쓰는 PostgreSQL 문장."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text


def drop_dead_connection_sooner(conn: Any) -> None:
    """이 연결의 서버 쪽 TCP keepalive 만 줄인다 — 끊긴 연결이 쥔 잠금을 서버가 약 2분 안에 풀게."""
    conn.execute(text("SELECT set_config('tcp_keepalives_idle', '60', false), "
                      "set_config('tcp_keepalives_interval', '10', false), "
                      "set_config('tcp_keepalives_count', '6', false)"))


def try_lock(conn: Any, key: str) -> bool:
    """세션 잠금을 기다리지 않고 잡아 본다. 잡았으면 참."""
    return bool(conn.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), {"k": key}).scalar())


def unlock(conn: Any, key: str) -> bool:
    """세션 잠금을 푼다. 이 연결이 쥐고 있던 것이면 참."""
    return bool(conn.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), {"k": key}).scalar())
