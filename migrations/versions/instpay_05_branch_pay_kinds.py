"""INSTPAY-05: 설치 시공비 줄 입력 종류에 MEASURE(지사 실측비 고침) · MONTHLY(지사 운영비용 고침)

Revision ID: instpay_05
Revises: prodpart_04_basic_by
Create Date: 2026-12-31

지사(협력사) 기사님에게 시공비와 따로 주는 실측비와 달마다 주는 운영비용을 회계팀이 고칠 때 쓰는 행이다.
금액은 ``amount``, 거리로 고쳤는지 금액으로 고쳤는지는 이미 있는 ``snapshot`` 칸에 둔다(칸을 더하지 않는다).

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 두 종류를 만들지 않고, 줄 입력을 읽을 때 모르는 종류는 건너뛴다):
  - 종류 제약(``ck_installer_pay_entries_kind``)에 두 종류를 더한다(지우고 다시 만든다).
  - 열쇠 제약 둘: MEASURE 는 주문 · 기사님이 비면 안 되고, MONTHLY 는 기사님만 있고 주문은 없다.
  - 부분 유일 색인 둘: 살아 있는 고침은 실측 하나(날 · 기사님 · 주문), 달 하나(그 달 1일 · 기사님)에 하나뿐이다.
  PostgreSQL 은 ALTER, SQLite 는 batch_alter_table(표를 다시 짓는다).

downgrade = 두 종류 행을 지운 뒤 색인과 열쇠 제약을 빼고 옛 종류 제약을 되살린다(고친 실측비 · 운영비용은 사라진다 — 무손실 아님).
마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py 의 ``InstallerPayEntry`` 와 같다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'instpay_05'
down_revision: Union[str, None] = 'prodpart_04_basic_by'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ENTRIES = 'installer_pay_entries'
KIND_CHECK = 'ck_installer_pay_entries_kind'
OLD_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE','TICK','MANUAL')"
NEW_KINDS = ("kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE','TICK','MANUAL',"
             "'MEASURE','MONTHLY')")
REF_CHECKS = (
    ('ck_installer_pay_entries_measure_ref', "kind <> 'MEASURE' OR (order_id IS NOT NULL AND worker_key IS NOT NULL)"),
    ('ck_installer_pay_entries_monthly_ref', "kind <> 'MONTHLY' OR (order_id IS NULL AND worker_key IS NOT NULL)"),
)
UNIQUE_INDEXES = (
    ('uq_installer_pay_entries_measure', ['work_date', 'worker_key', 'order_id'], "kind = 'MEASURE' AND voided_at IS NULL"),
    ('uq_installer_pay_entries_monthly', ['work_date', 'worker_key'], "kind = 'MONTHLY' AND voided_at IS NULL"),
)


def upgrade() -> None:
    """종류 제약에 두 종류를 더하고 열쇠 제약 · 부분 유일 색인을 만든다."""
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(NEW_KINDS))
        for name, rule in REF_CHECKS:
            batch.create_check_constraint(name, sa.text(rule))
    for name, columns, where in UNIQUE_INDEXES:
        op.create_index(name, ENTRIES, columns, unique=True, postgresql_where=sa.text(where), sqlite_where=sa.text(where))


def downgrade() -> None:
    """두 종류 행을 지운 뒤, 색인과 열쇠 제약을 빼고 옛 종류 제약으로 되돌린다."""
    op.execute(sa.text(f"DELETE FROM {ENTRIES} WHERE kind IN ('MEASURE','MONTHLY')"))
    for name, _columns, _where in UNIQUE_INDEXES:
        op.drop_index(name, table_name=ENTRIES)
    with op.batch_alter_table(ENTRIES) as batch:
        for name, _rule in REF_CHECKS:
            batch.drop_constraint(name, type_='check')
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(OLD_KINDS))
