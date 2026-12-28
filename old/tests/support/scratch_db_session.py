"""DB 세션 시험 도움 — FOMS_TEST_DATABASE_URL 이 있으면 임시 PG DB, 없으면 SQLite 메모리."""

from __future__ import annotations

import uuid
from typing import Callable, Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from db import Base
from foms.services.db_url_resolver import PG_SQLALCHEMY_DRIVER
from tests.postgres.conftest import (
    _admin_dsn_from_env,
    _raw_connect,
    assert_local_admin_url,
    assert_test_db_name,
)


def make_pg_engine(prefix: str) -> tuple[Engine, Callable[[], None]]:
    """throwaway ``foms_test_<prefix>_*`` PG DB 를 만들고 (engine, drop) 반환(local-only·env DSN)."""
    admin_url = assert_local_admin_url(_admin_dsn_from_env())
    admin_dbname = admin_url.database or "postgres"
    db_name = assert_test_db_name(f"foms_test_{prefix}_{uuid.uuid4().hex[:12]}")

    conn = _raw_connect(admin_url, admin_dbname)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{db_name}"')
    finally:
        conn.close()

    engine = create_engine(
        admin_url.set(drivername=f"postgresql+{PG_SQLALCHEMY_DRIVER}", database=db_name),
        connect_args={"client_encoding": "utf8"},
    )

    def _drop() -> None:
        engine.dispose()
        assert_test_db_name(db_name)  # defense in depth before DROP
        c = _raw_connect(admin_url, admin_dbname)
        c.autocommit = True
        try:
            with c.cursor() as cur:
                cur.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()",
                    (db_name,),
                )
                cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
        finally:
            c.close()

    return engine, _drop


def session_for(prefix: str) -> Iterator[Session]:
    """PG(있으면) 또는 SQLite 메모리 세션을 내고 끝나면 닫고 지운다."""
    if _admin_dsn_from_env():
        engine, drop = make_pg_engine(prefix)
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        drop = engine.dispose

    Base.metadata.create_all(bind=engine)
    sess = sessionmaker(bind=engine)()
    try:
        yield sess
    finally:
        sess.close()
        drop()
