"""네이버 견줌 틀(``naver_twin``)의 DB 출발선. 지금 모습을 적어 두고, 되돌리고, 그 뒤 바뀐 줄을 찾는다."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import sqlalchemy as sa

_KEEP = "twin_start"


@contextmanager
def start_of(session: Any) -> Iterator[Start]:
    """지금 DB 를 출발선으로 삼는다. 끝나면 시험이 들고 있던 줄을 세션에 다시 붙여 준다."""
    session.commit()
    held = list(session.identity_map.values())
    engine = session.get_bind()
    if not isinstance(engine, sa.Engine):
        raise TypeError("출발선으로 되돌리려면 진짜로 commit 하는 세션이어야 합니다. pg_session 대신 pg_twin.session 을 쓰세요.")
    start = (_Sqlite if engine.dialect.name == "sqlite" else _Postgres)(session, engine)
    try:
        yield start
    finally:
        session.rollback()
        start.drop()
        session.expunge_all()
        session.add_all(held)
        session.expire_all()


class Start:
    """적어 둔 출발선."""

    def __init__(self, session: Any, engine: sa.Engine) -> None:
        from db import Base

        self._session, self._engine = session, engine
        with engine.connect() as link:
            self._tables = sorted(sa.inspect(link).get_table_names())
        self._keys = {table.name: [column.name for column in table.primary_key] for table in Base.metadata.tables.values()}
        self._rows = self._read()
        self.save()

    def save(self) -> None:
        raise NotImplementedError

    def load(self) -> None:
        raise NotImplementedError

    def drop(self) -> None:
        """적어 둔 것을 치운다."""

    def restore(self) -> None:
        """DB 를 출발선으로 되돌리고 세션을 비운다."""
        self._session.rollback()
        self._session.expunge_all()
        self.load()

    def changes(self) -> dict[str, list[dict[str, Any]]]:
        """출발선 뒤로 새로 생기거나 바뀌거나 지워진 줄. 바뀐 줄은 바뀐 칸만 담는다."""
        found: dict[str, list[dict[str, Any]]] = {}
        for table, now in self._read().items():
            before = self._rows[table]
            rows = [{"새 줄": row} if key not in before else
                    {"바뀐 줄": key, "칸": {name: value for name, value in row.items() if not _same(value, before[key][name])}}
                    for key, row in now.items() if key not in before or not _same(row, before[key])]
            rows += [{"지운 줄": key} for key in before if key not in now]
            if rows:
                found[table] = rows
        return found

    def _read(self) -> dict[str, dict[str, dict[str, Any]]]:
        """모든 표의 모든 줄. 줄은 기본 키 차례로 놓는다."""
        tables = {}
        with self._engine.connect() as link:
            for table in self._tables:
                rows = [{name: _open(value) for name, value in row.items()}
                        for row in link.execute(sa.text(f'SELECT * FROM "{table}"')).mappings()]
                keyed = [([row[name] for name in self._keys.get(table) or row], row) for row in rows]
                keyed.sort(key=lambda pair: [(value is None, type(value).__name__, value if isinstance(value, (int, str))
                                              else str(value)) for value in pair[0]])
                tables[table] = {repr(key): row for key, row in keyed}
        return tables


def _same(one: Any, other: Any) -> bool:
    """JSON 의 칸 차례까지 같은가."""
    return repr(one) == repr(other)


def _open(value: Any) -> Any:
    """SQLite 는 JSON 을 글로 준다. 다른 칸이 한눈에 보이게 풀어 놓는다."""
    if isinstance(value, str) and value[:1] in ("{", "["):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


class _Sqlite(Start):
    def save(self) -> None:
        self._copy = sqlite3.connect(":memory:")
        self._over(lambda real: real.backup(self._copy))

    def load(self) -> None:
        self._over(self._copy.backup)

    def drop(self) -> None:
        self._copy.close()

    def _over(self, work: Any) -> None:
        link = self._engine.raw_connection()
        try:
            work(link.driver_connection)
        finally:
            link.close()


class _Postgres(Start):
    def save(self) -> None:
        with self._engine.begin() as link:
            link.exec_driver_sql(f"DROP SCHEMA IF EXISTS {_KEEP} CASCADE")
            link.exec_driver_sql(f"CREATE SCHEMA {_KEEP}")
            for table, rows in self._rows.items():
                if rows:
                    link.exec_driver_sql(f'CREATE TABLE {_KEEP}."{table}" AS TABLE public."{table}"')
            self._columns = {table: ", ".join(f'"{name}"' for name in names) for table, names in link.execute(sa.text(
                "SELECT table_name, array_agg(column_name::text ORDER BY ordinal_position) "
                "FROM information_schema.columns "
                "WHERE table_schema = 'public' AND is_generated = 'NEVER' GROUP BY table_name"))}
            self._numbers = link.execute(sa.text(
                "SELECT quote_ident(schemaname) || '.' || quote_ident(sequencename), "
                "coalesce(last_value, start_value), last_value IS NOT NULL "
                "FROM pg_sequences WHERE schemaname = 'public'")).all()

    def load(self) -> None:
        with self._engine.begin() as link:
            # 외래 키와 트리거를 잠깐 쉬게 한다. 이 트랜잭션에서만 그렇다.
            link.exec_driver_sql("SET LOCAL session_replication_role = replica")
            link.exec_driver_sql("SET LOCAL lock_timeout = '10s'")
            for table, rows in self._rows.items():
                link.exec_driver_sql(f'DELETE FROM public."{table}"')
                if rows:
                    names = self._columns[table]
                    link.exec_driver_sql(f'INSERT INTO public."{table}" ({names}) OVERRIDING SYSTEM VALUE '
                                         f'SELECT {names} FROM {_KEEP}."{table}"')
            for name, last, used in self._numbers:
                link.execute(sa.text("SELECT setval(CAST(:name AS regclass), :last, :used)"),
                             {"name": name, "last": last, "used": used})

    def drop(self) -> None:
        with self._engine.begin() as link:
            link.exec_driver_sql(f"DROP SCHEMA IF EXISTS {_KEEP} CASCADE")
