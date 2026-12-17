"""NOTIFFACTS-01: 알림 줄에 사실 칸 — notifications.facts (JSONB, 비어도 됨)

Revision ID: notiffacts_01
Revises: askind_01
Create Date: 2026-12-17

설계 정본: ``docs/specs/2026-12-17-notification-text-and-link_SPEC.md`` 3-4절.

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 칸을 모르고 그대로 돈다):
  칸 더하기 ``facts`` JSONB NULL 허용 — 기본값 · 색인 · 채우기 없음. 옛 알림은 NULL 로 남는다.

downgrade = 칸 지움(다른 칸은 그대로). 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'notiffacts_01'
down_revision: Union[str, None] = 'askind_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'notifications'
COLUMN = 'facts'


def upgrade() -> None:
    """칸 더하기(채우기 없음)."""
    op.add_column(TABLE, sa.Column(COLUMN, postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    """칸 지움(다른 칸은 그대로)."""
    op.drop_column(TABLE, COLUMN)
