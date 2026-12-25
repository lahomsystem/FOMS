"""새벽 견주기를 PostgreSQL 에서 처음부터 끝까지. 읽기 전용은 DB 가 스스로 거절하는 것이라 여기서도 본다."""
from __future__ import annotations

import subprocess
import sys
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from tests.support import night_compare_checks
from tools.cron.compare_areas import child_env

RAW = """
import sys, psycopg
with psycopg.connect(sys.argv[1]) as raw:
    print(raw.execute("SHOW default_transaction_read_only").fetchone()[0], raw.execute("SHOW statement_timeout").fetchone()[0])
"""


@pytest.fixture()
def night_url(pg_admin_url) -> Iterator[str]:
    """시험 하나만 쓰는 빈 DB. 다른 시험의 자료와 섞이지 않는다."""
    admin = pg_admin_url.set(drivername="postgresql").render_as_string(hide_password=False)
    name = f"foms_test_night_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin, autocommit=True) as raw:
        raw.execute(f'CREATE DATABASE "{name}"')
    try:
        yield pg_admin_url.set(drivername="postgresql+psycopg", database=name).render_as_string(hide_password=False)
    finally:
        with psycopg.connect(admin, autocommit=True) as raw:
            raw.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


def test_postgres_from_start_to_end(night_url, tmp_path, monkeypatch, capfd) -> None:
    night_compare_checks.check(night_url, tmp_path, monkeypatch, capfd)


def test_connections_outside_sqlalchemy_are_read_only_too(night_url) -> None:
    said = subprocess.run([sys.executable, "-c", RAW, night_url.replace("+psycopg", "")], env=child_env(),
                          capture_output=True, text=True, check=True).stdout
    assert said.split() == ["on", "1min"]
