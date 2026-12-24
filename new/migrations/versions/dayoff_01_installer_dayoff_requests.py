"""DAYOFF-01: 시공팀 휴무 신청 표 — installer_dayoff_requests

Revision ID: dayoff_01
Revises: askind_01
Create Date: 2026-12-17

설계 정본: ``docs/specs/2026-12-17-installer-dayoff-and-notices_SPEC.md`` §1(사장님 2026-12-17 "시공팀 비번신청 할 수 있게").

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 표를 모르고 그대로 돈다):
  표 신설뿐이고 기존 자료는 건드리지 않는다. 색인 둘(``status`` · ``user_id``)은 빈 표에 만들어 잠금이 짧다.

downgrade = 표 지움. 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py 의
``InstallerDayoffRequest`` 와 같다(server_default 없음 — migration_chain 지문 정합).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'dayoff_01'
down_revision: Union[str, None] = 'askind_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'installer_dayoff_requests'
_JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    """표와 색인 둘을 만든다."""
    op.create_table(
        TABLE,
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('worker_name', sa.String(200), nullable=False),
        sa.Column('dates', _JSON, nullable=False),
        sa.Column('memo', sa.Text(), nullable=True),
        sa.Column('status', sa.String(12), nullable=False),
        sa.Column('reject_reason', sa.Text(), nullable=True),
        sa.Column('decided_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('decided_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('WAITING','APPROVED','REJECTED','CANCELED')",
                           name='ck_installer_dayoff_requests_status'),
    )
    op.create_index('ix_installer_dayoff_requests_status', TABLE, ['status'])
    op.create_index('ix_installer_dayoff_requests_user_id', TABLE, ['user_id'])


def downgrade() -> None:
    """표를 지운다(색인은 표와 함께 지워진다)."""
    op.drop_index('ix_installer_dayoff_requests_user_id', table_name=TABLE)
    op.drop_index('ix_installer_dayoff_requests_status', table_name=TABLE)
    op.drop_table(TABLE)
