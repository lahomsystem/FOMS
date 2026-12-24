"""INSTPAY-02: 기사님 시공비 문의 표 — installer_pay_inquiry + 줄 입력 종류에 ADVANCE(가불)

Revision ID: instpay_02
Revises: notifoff_01
Create Date: 2026-12-19

설계 정본: ``docs/specs/2026-12-19-installer-pay-phone-dashboard_SPEC.md`` §3.4(기사님이 명세서 줄을 보고 사무실에 묻는 문의).

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 표를 모르고 그대로 돈다):
  표 신설뿐이고 기존 자료는 건드리지 않는다. 색인 하나(``month`` + ``worker_key``)는 빈 표에 만들어 잠금이 짧다.

같은 마이그레이션에서 ``installer_pay_entries`` 의 종류 제약(``ck_installer_pay_entries_kind``)에 ``ADVANCE`` 를 더한다
(지우고 다시 만든다 — 칸은 더하지 않는다. PostgreSQL 은 ALTER 두 줄, SQLite 는 batch_alter_table).

downgrade = ADVANCE 행을 지우고 옛 종류 제약을 되살린 뒤 표 지움(가불 기록은 사라진다 — 무손실 아님). 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py 의
``InstallerPayInquiry`` 와 같다(server_default 없음 — migration_chain 지문 정합).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'instpay_02'
down_revision: Union[str, None] = 'notifoff_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'installer_pay_inquiry'
INDEX = 'ix_installer_pay_inquiry_month_worker'
_JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')

ENTRIES = 'installer_pay_entries'
KIND_CHECK = 'ck_installer_pay_entries_kind'
OLD_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY')"
NEW_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE')"


def _swap_kind_check(condition: str) -> None:
    """종류 제약을 지우고 ``condition`` 으로 다시 만든다(SQLite 는 표를 다시 짓는 batch)."""
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(condition))


def upgrade() -> None:
    """표와 색인 하나를 만들고, 줄 입력 종류 제약에 ADVANCE 를 더한다."""
    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('month', sa.String(7), nullable=False),
        sa.Column('worker_key', sa.String(200), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('line_ref', _JSON, nullable=False),
        sa.Column('reason', sa.String(20), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('status', sa.String(8), nullable=False),
        sa.Column('answer', sa.Text(), nullable=True),
        sa.Column('answered_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('answered_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('OPEN','DONE')", name='ck_installer_pay_inquiry_status'),
        sa.CheckConstraint("reason IN ('UNITS','MATE','MISSING_DAY','FREIGHT_EXTRA','OTHER')",
                           name='ck_installer_pay_inquiry_reason'),
    )
    op.create_index(INDEX, TABLE, ['month', 'worker_key'])
    _swap_kind_check(NEW_KINDS)


def downgrade() -> None:
    """ADVANCE 행을 지우고 옛 종류 제약으로 되돌린 뒤, 표를 지운다(색인은 표와 함께 지워진다)."""
    op.execute(sa.text(f"DELETE FROM {ENTRIES} WHERE kind = 'ADVANCE'"))
    _swap_kind_check(OLD_KINDS)
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_table(TABLE)
