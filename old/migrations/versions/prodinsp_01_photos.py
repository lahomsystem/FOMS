"""최종 검수 사진 표 production_inspect_photos

Revision ID: prodinsp_01_photos
Revises: instpay_04
Create Date: 2026-12-23

설계 정본: ``docs/specs/2026-12-23-production-inspect-photos_SPEC.md``(사장님 2026-12-23 승인).

빈 표 하나를 새로 만든다 — 옛 코드는 이 표를 모르고 그대로 돈다(마이그레이션 먼저 → 코드). 빈 표라 색인도 보통 방법으로 만든다.
downgrade 는 표를 지운다 — 그 사이 쌓인 사진 기록이 사라진다(파일은 저장소에 남는다).

``models`` 를 import 하지 않는다. DDL 은 models.py ``ProductionInspectPhoto`` 와 같다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'prodinsp_01_photos'
down_revision: Union[str, None] = 'instpay_04'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'production_inspect_photos'
INDEX = 'ix_production_inspect_photos_order_ident'


def _user_fk_column(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer, 'sqlite'), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False),
        sa.Column('drawing_ident', sa.String(520), nullable=False),
        sa.Column('drawing_key', sa.String(500), nullable=False),
        sa.Column('factory', sa.SmallInteger(), nullable=False),
        sa.Column('storage_key', sa.String(500), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        _user_fk_column('created_by_user_id'),
        sa.Column('upload_token', sa.String(64), nullable=True),
        sa.Column('created_by_name', sa.String(120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        _user_fk_column('deleted_by_user_id'),
        sa.Column('deleted_by_name', sa.String(120), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('factory IN (1, 2)', name='ck_production_inspect_photos_factory'),
        sa.UniqueConstraint('storage_key', name='uq_production_inspect_photos_storage_key'),
        sa.UniqueConstraint('order_id', 'upload_token', name='uq_production_inspect_photos_upload_token'),
    )
    op.create_index(INDEX, TABLE, ['order_id', 'drawing_ident'])


def downgrade() -> None:
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_table(TABLE)
