"""워커 한 바퀴가 남긴 것을 적는 장치. 로그 · SQL · 모든 표의 줄을 글로 바꾼다. `worker_turns` 가 워커와 같은 프로세스에서 켠다."""
from __future__ import annotations

import contextlib
import logging
import sqlite3
import uuid
from typing import Any, Iterator


def fix_random() -> None:
    """실행마다 달라지는 번호 · 이름을 정해진 차례로 나오게 한다. 같은 코드를 두 번 돌려 같은 글이 나와야 견줄 수 있다."""
    import os
    import random
    import secrets
    import socket

    count = iter(range(1, 1 << 60))
    uuid.uuid4 = lambda: uuid.UUID(int=next(count), version=4)
    secrets.token_bytes = lambda nbytes=None: next(count).to_bytes(nbytes or 32, "big")
    secrets.choice = lambda seq: seq[next(count) % len(seq)]
    os.getpid = lambda: 4242
    socket.gethostname = lambda: "qa-worker"
    random.seed(0)


def record_logs(lines: list[str]) -> None:
    """찍히는 로그마다 이름 · 등급 · 글 · 예외 종류를 적는다. 등급이 낮아 안 찍히는 것은 여기서도 안 적힌다."""
    real = logging.Logger.callHandlers

    def call_handlers(self: logging.Logger, record: logging.LogRecord) -> None:
        error = f" !{record.exc_info[0].__name__}: {record.exc_info[1]}" if record.exc_info and record.exc_info[0] else ""
        lines.append(f"{record.name} {record.levelname} {record.getMessage()}{error}")
        real(self, record)

    logging.Logger.callHandlers = call_handlers


def record_sql(lines: list[str]) -> None:
    """어느 엔진에서든 나간 SQL 과 그 값, 마무리(COMMIT · ROLLBACK)를 차례대로 적는다. 워커가 스스로 만드는 엔진까지 잡는다."""
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    event.listen(Engine, "before_cursor_execute", lambda _c, _cur, sql, values, _ctx, _many: lines.append(f"{' '.join(sql.split())} <- {values!r}"))
    event.listen(Engine, "commit", lambda _c: lines.append("COMMIT"))
    event.listen(Engine, "rollback", lambda _c: lines.append("ROLLBACK"))


def teach_sqlite(clock_now: Any) -> None:
    """PostgreSQL 에만 있는 함수를 SQLite 에도 넣는다. 자물쇠는 늘 잡힌 것으로 답한다(워커가 하나뿐인 장면만 SQLite 에서 돈다)."""
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    def connect(connection: Any, _record: Any) -> None:
        if isinstance(connection, sqlite3.Connection):
            connection.create_function("hashtext", 1, len)
            connection.create_function("pg_try_advisory_lock", 1, lambda _key: 1)
            connection.create_function("pg_advisory_unlock", 1, lambda _key: 1)
            connection.create_function("current_timestamp", 0, lambda: clock_now().strftime("%Y-%m-%d %H:%M:%S"))

    event.listen(Engine, "connect", connect)


@contextlib.contextmanager
def _opened(url: str) -> Iterator[Any]:
    if url.startswith("sqlite"):
        connection = sqlite3.connect(url.removeprefix("sqlite:///"))
    else:
        import psycopg

        connection = psycopg.connect(url)
    with contextlib.closing(connection):
        yield connection


def rename(url: str, old: str, new: str) -> None:
    """표 이름을 바꾼다. 표를 못 쓰게 된 때를 만들 때 쓴다."""
    with _opened(url) as db:
        db.execute(f'alter table "{old}" rename to "{new}"')
        db.commit()


def table_rows(url: str) -> list[str]:
    """모든 표의 모든 줄을 `표 {칸: 값}` 으로. 번호 차례라 앞 바퀴와 나란히 읽힌다."""
    find = ("select name from sqlite_master where type = 'table' order by 1" if url.startswith("sqlite")
            else "select tablename from pg_tables where schemaname = 'public' order by 1")
    out = []
    with _opened(url) as db:
        for (name,) in db.execute(find).fetchall():
            rows = db.execute(f'select * from "{name}" order by 1')
            columns = [column[0] for column in rows.description]
            out += [f"{name} {dict(zip(columns, row))}" for row in rows.fetchall()]
    return out


def ledger_rows(url: str) -> dict[str, dict[str, Any]]:
    """대기 장부만 이름으로 찾아볼 수 있게. 배달된 수를 셀 때 쓴다."""
    with _opened(url) as db:
        rows = db.execute("select dedupe_key, effect_type, status, attempts from domain_side_effect_outbox order by id")
        return {key: {"effect": effect, "status": status, "attempts": attempts} for key, effect, status, attempts in rows.fetchall()}
