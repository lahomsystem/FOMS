"""설치 시공비 줄 입력 종류 ``WORKER`` · ``CATEGORY``(``instpay_01``) PostgreSQL 레인 — 마이그레이션 왕복 · 제약.

① ``instpay_01`` 내리기 → 올리기가 모델(create_all)과 같은 검사 제약 · 부분 유일 색인을 되살린다(정의 글자까지).
② 올린 뒤: (날, 주문, 품목)마다 살아 있는 시공자 정하기는 하나뿐 — 무효로 돌린 것은 비껴간다. 품목이 빈 정하기는 막힌다.
③ 내리면 두 종류 행이 지워지고 옛 종류 제약이 돌아와 ``WORKER`` 를 받지 않는다(음성 대조군). 다시 올리면 받는다.
DDL 은 늘 되돌리는 트랜잭션 안에서만 돈다. ``FOMS_TEST_DATABASE_URL`` 이 없으면 건너뛴다.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Optional

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from models import Order, User
from tests.postgres._helpers import ddl_conn, run_migration, time_suffix  # noqa: F401  (fixture)
from tests.postgres._installer_pay_chain import chain_from, downgrade_chain, upgrade_chain

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "instpay_01_entry_pick_kinds.py"
TABLE = "installer_pay_entries"


def _load_migration(path: Path = MIGRATION, name: str = "instpay_01_pg"):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _shape(conn) -> tuple[dict, dict]:
    checks = dict(conn.execute(text(
        "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = 'installer_pay_entries'::regclass AND contype = 'c'")).all())
    indexes = dict(conn.execute(text(
        "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'installer_pay_entries'")).all())
    return checks, indexes


def test_the_migration_round_trip_restores_the_create_all_shape(ddl_conn):  # noqa: F811
    chain = chain_from(1)  # 뒤 마이그레이션도 종류 제약을 넓히므로 끝까지 내렸다가 끝까지 올린다
    module = chain[0]
    before = _shape(ddl_conn)
    downgrade_chain(ddl_conn, chain)
    down = _shape(ddl_conn)
    upgrade_chain(ddl_conn, chain[:1])
    assert "'ADVANCE'" not in _shape(ddl_conn)[0][module.KIND_CHECK]
    upgrade_chain(ddl_conn, chain[1:])
    after = _shape(ddl_conn)

    picks = {name for name, _cols, _where in module.UNIQUE_INDEXES}
    assert picks <= set(before[1]) and module.PICK_REF_CHECK in before[0]
    assert "'WORKER'" in before[0][module.KIND_CHECK]
    assert not picks & set(down[1]) and module.PICK_REF_CHECK not in down[0]
    assert "'WORKER'" not in down[0][module.KIND_CHECK]
    assert after == before


def _seed(conn) -> tuple[int, int]:
    session = Session(bind=conn)
    tag = time_suffix()
    user = User(username=f"instpay_{tag}", password=generate_password_hash("pw"), role="ADMIN", name="시험",
                is_active=True)
    order = Order(received_date="2031-02-01", customer_name="가짜 손님", phone="010-0000-0000", address="서울",
                  product="붙박이장")
    session.add_all([user, order])
    session.flush()
    return int(user.id), int(order.id)


def _insert(conn, user_id: int, order_id: int, kind: str = "WORKER", *, item_ref: Optional[str] = "i1",
            voided: bool = False) -> None:
    conn.execute(text(
        f"INSERT INTO {TABLE} (kind, work_date, order_id, item_ref, amount, created_by_user_id, created_at, voided_at) "
        "VALUES (:kind, DATE '2031-03-05', :order_id, :item_ref, 0, :user_id, now(), "
        "CASE WHEN :voided THEN now() ELSE NULL END)"),
        {"kind": kind, "order_id": order_id, "item_ref": item_ref, "user_id": user_id, "voided": voided})


def _refused(conn, *args, **kw) -> bool:
    try:
        with conn.begin_nested():
            _insert(conn, *args, **kw)
    except IntegrityError:
        return True
    return False


def test_one_live_pick_per_item_and_downgrade_clears_the_kinds(ddl_conn):  # noqa: F811
    module = _load_migration()
    user_id, order_id = _seed(ddl_conn)
    _insert(ddl_conn, user_id, order_id, "WORKER")
    assert _refused(ddl_conn, user_id, order_id, "WORKER")                         # 살아 있는 것은 하나뿐
    assert not _refused(ddl_conn, user_id, order_id, "WORKER", voided=True)       # 무효로 돌린 것은 비껴간다
    assert not _refused(ddl_conn, user_id, order_id, "CATEGORY")                  # 종류가 다르면 따로 하나
    assert _refused(ddl_conn, user_id, order_id, "CATEGORY")
    assert _refused(ddl_conn, user_id, order_id, "WORKER", item_ref=None)         # 품목이 빈 정하기는 막는다

    run_migration(ddl_conn, module.downgrade)
    left = ddl_conn.execute(text(f"SELECT count(*) FROM {TABLE} WHERE kind IN ('WORKER','CATEGORY')")).scalar()
    assert left == 0
    assert _refused(ddl_conn, user_id, order_id, "WORKER")                         # 옛 종류 제약
    assert not _refused(ddl_conn, user_id, order_id, "EXTRA")                     # 옛 종류는 그대로 받는다

    run_migration(ddl_conn, module.upgrade)
    assert not _refused(ddl_conn, user_id, order_id, "WORKER")


@pytest.mark.parametrize("kind", ["WORKER", "CATEGORY"])
def test_pick_rows_need_an_order(ddl_conn, kind):  # noqa: F811
    user_id, _order_id = _seed(ddl_conn)
    assert _refused(ddl_conn, user_id, None, kind)


def _insert_branch(conn, user_id: int, kind: str, *, order_id: Optional[int], worker: Optional[str] = "지사가",
                   day: str = "2031-03-05", voided: bool = False) -> None:
    conn.execute(text(
        f"INSERT INTO {TABLE} (kind, work_date, worker_key, worker_name, order_id, amount, created_by_user_id, created_at, "
        "voided_at) VALUES (:kind, CAST(:day AS date), :worker, :worker, :order_id, 7000, :user_id, now(), "
        "CASE WHEN :voided THEN now() ELSE NULL END)"),
        {"kind": kind, "day": day, "worker": worker, "order_id": order_id, "user_id": user_id, "voided": voided})


def _refused_branch(conn, *args, **kw) -> bool:
    try:
        with conn.begin_nested():
            _insert_branch(conn, *args, **kw)
    except IntegrityError:
        return True
    return False


def test_branch_pay_kinds_keep_one_live_row_and_downgrade_clears_them(ddl_conn):  # noqa: F811
    """``instpay_05`` — 살아 있는 실측비 고침은 (날, 기사님, 주문)마다, 운영비용 고침은 (달 1일, 기사님)마다 하나뿐이다."""
    module = _load_migration(ROOT / "migrations" / "versions" / "instpay_05_branch_pay_kinds.py", "instpay_05_pg")
    user_id, order_id = _seed(ddl_conn)
    _insert_branch(ddl_conn, user_id, "MEASURE", order_id=order_id)
    assert _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id)
    assert not _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id, voided=True)
    assert not _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id, day="2031-03-06")   # 다시 잰 날은 따로
    assert _refused_branch(ddl_conn, user_id, "MEASURE", order_id=None, day="2031-03-07")           # 주문이 비면 막는다
    assert _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id, worker=None, day="2031-03-07")

    _insert_branch(ddl_conn, user_id, "MONTHLY", order_id=None, day="2031-03-01")
    assert _refused_branch(ddl_conn, user_id, "MONTHLY", order_id=None, day="2031-03-01")
    assert not _refused_branch(ddl_conn, user_id, "MONTHLY", order_id=None, day="2031-03-01", worker="지사나")
    assert not _refused_branch(ddl_conn, user_id, "MONTHLY", order_id=None, day="2031-04-01")
    assert _refused_branch(ddl_conn, user_id, "MONTHLY", order_id=order_id, day="2031-05-01")       # 달 하나의 돈이라 주문이 없다
    assert _refused_branch(ddl_conn, user_id, "MONTHLY", order_id=None, worker=None, day="2031-05-01")

    run_migration(ddl_conn, module.downgrade)
    assert ddl_conn.execute(text(f"SELECT count(*) FROM {TABLE} WHERE kind IN ('MEASURE','MONTHLY')")).scalar() == 0
    assert _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id)                         # 옛 종류 제약
    assert not _refused_branch(ddl_conn, user_id, "MANUAL", order_id=order_id)                      # 옛 종류는 그대로 받는다
    run_migration(ddl_conn, module.upgrade)
    assert not _refused_branch(ddl_conn, user_id, "MEASURE", order_id=order_id)
