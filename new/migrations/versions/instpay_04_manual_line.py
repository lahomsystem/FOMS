"""INSTPAY-04: 설치 시공비 줄 입력 종류에 MANUAL(직접 넣은 줄) — 종류 제약 · 열쇠 제약

Revision ID: instpay_04
Revises: instpay_03
Create Date: 2026-12-22

정산 > 설치 시공비 > 기사님 세부 창에서 회계팀이 ERP 가 셈하지 못하는 일(옛 기록 · 반씩 나눈 재시공)을 줄로 직접 넣는다.
``amount`` 가 시공비이고, 제품 이름 · 자수 · 운임은 이미 있는 ``snapshot`` 칸에 둔다(칸을 더하지 않는다).

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 MANUAL 을 만들지 않고, 줄 입력을 읽을 때 모르는 종류는 건너뛴다):
  - 종류 제약(``ck_installer_pay_entries_kind``)에 ``MANUAL`` 을 더한다(지우고 다시 만든다).
  - 열쇠 제약(``ck_installer_pay_entries_manual_ref``): MANUAL 은 주문 · 기사님이 비면 안 된다.
  PostgreSQL 은 ALTER, SQLite 는 batch_alter_table(표를 다시 짓는다).

downgrade = MANUAL 행을 지운 뒤 열쇠 제약을 빼고 옛 종류 제약을 되살린다(직접 넣은 줄은 사라진다 — 무손실 아님).
마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py 의 ``InstallerPayEntry`` 와 같다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'instpay_04'
down_revision: Union[str, None] = 'instpay_03'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ENTRIES = 'installer_pay_entries'
KIND_CHECK = 'ck_installer_pay_entries_kind'
MANUAL_REF_CHECK = 'ck_installer_pay_entries_manual_ref'
OLD_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE','TICK')"
NEW_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE','TICK','MANUAL')"
MANUAL_REF = "kind <> 'MANUAL' OR (order_id IS NOT NULL AND worker_key IS NOT NULL)"


def upgrade() -> None:
    """종류 제약에 MANUAL 을 더하고 열쇠 제약을 만든다."""
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(NEW_KINDS))
        batch.create_check_constraint(MANUAL_REF_CHECK, sa.text(MANUAL_REF))


def downgrade() -> None:
    """MANUAL 행을 지운 뒤, 열쇠 제약을 빼고 옛 종류 제약으로 되돌린다."""
    op.execute(sa.text(f"DELETE FROM {ENTRIES} WHERE kind = 'MANUAL'"))
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(MANUAL_REF_CHECK, type_='check')
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(OLD_KINDS))
