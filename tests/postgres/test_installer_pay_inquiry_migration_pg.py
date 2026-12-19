"""시공비 문의 표 · 가불 종류(``instpay_02``) PostgreSQL 레인 — 마이그레이션 왕복.

내리면 문의 표가 없어지고 종류 제약이 ``ADVANCE`` 를 받지 않는다(음성 대조군). 다시 올리면 표 · 색인 · 제약이
모델(create_all)과 같은 글자로 돌아온다. DDL 은 늘 되돌리는 트랜잭션 안에서만 돈다.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from sqlalchemy import text

from tests.postgres._helpers import ddl_conn, run_migration  # noqa: F401  (fixture)

MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "instpay_02_installer_pay_inquiry.py"


def _load():
    spec = importlib.util.spec_from_file_location("instpay_02_pg_rt", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _shape(conn, module) -> tuple:
    kind = conn.execute(text(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :n"), {"n": module.KIND_CHECK}).scalar()
    table = conn.execute(text("SELECT to_regclass(:t)"), {"t": module.TABLE}).scalar()
    checks = dict(conn.execute(text(
        "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = to_regclass(:t) AND contype = 'c'"), {"t": module.TABLE}).all()) if table else {}
    indexes = dict(conn.execute(text(
        "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = :t"), {"t": module.TABLE}).all())
    return kind, table, checks, indexes


def test_inquiry_migration_round_trip_restores_the_create_all_shape(ddl_conn):  # noqa: F811
    module = _load()
    before = _shape(ddl_conn, module)
    run_migration(ddl_conn, module.downgrade)
    down = _shape(ddl_conn, module)
    run_migration(ddl_conn, module.upgrade)
    after = _shape(ddl_conn, module)

    assert "'ADVANCE'" in before[0] and before[1] is not None and module.INDEX in before[3]
    assert "'ADVANCE'" not in down[0] and down[1] is None and not down[3]
    assert after == before
