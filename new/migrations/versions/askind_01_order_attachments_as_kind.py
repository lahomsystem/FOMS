"""ASKIND-01: AS 첨부 종류 칸 — order_attachments.as_kind('drawing' = AS 도면, NULL = 사진)

Revision ID: askind_01
Revises: asinst_01
Create Date: 2026-12-17

설계 정본: ``docs/specs/2026-12-17-as-attachment-kind_SPEC.md`` §1. 사무실이 AS 첨부를 올릴 때 사진인지 도면인지 고른다.

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 칸을 모르고 그대로 돈다):
  칸 더하기 ``as_kind`` String(16) NULL 허용 — 기본값 · 색인 · 채우기 없음(PG 는 표를 다시 쓰지 않는다, 잠금 짧음).
  이미 올라간 첨부는 모두 NULL(사진)로 남는다.

downgrade = 칸 지움(다른 칸은 그대로). 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다.
server_default 없음 — migration_chain 지문(models.py ↔ 마이그레이션 재생) 정합.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'askind_01'
down_revision: Union[str, None] = 'asinst_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'order_attachments'
COLUMN = 'as_kind'


def upgrade() -> None:
    """칸 더하기(채우기 없음)."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.String(length=16), nullable=True))


def downgrade() -> None:
    """칸 지움(다른 칸은 그대로)."""
    op.drop_column(TABLE, COLUMN)
