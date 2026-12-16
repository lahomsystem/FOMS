"""REMAKE-00: 재시공(장 하나만 다시 만들기) 열린 건 상태 투영 컬럼 + 부분 인덱스

Revision ID: remake_00
Revises: mine_main_installers_idx_00
Create Date: 2026-12-16

재시공 건의 정본은 ``structured_data['remake']`` 다. 출고 · 공장 · 도면 화면이 "재시공 열린 주문"을
SQL 술어로 고르도록 ``as_axis_status`` 와 같은 꼴의 플랫 투영 컬럼을 하나 둔다(설계서
2026-12-16-remake-one-item §3). 열린 건이 없으면 NULL 이라 부분 인덱스는 열린 행만 담는다.

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. 새 칸이라 백필은 없다.
``downgrade()`` 는 인덱스 · 컬럼 제거다(파생값이라 원본 데이터 손실 없음).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'remake_00'
down_revision: Union[str, None] = 'mine_main_installers_idx_00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'orders'
COLUMN = 'remake_status'
INDEX = 'ix_orders_remake_status'


def upgrade() -> None:
    """재시공 투영 컬럼 + 열린 행만 담는 부분 인덱스."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.String(length=16), nullable=True))
    op.create_index(
        INDEX, TABLE, [COLUMN],
        unique=False,
        postgresql_where=sa.text(f'{COLUMN} IS NOT NULL'),
    )


def downgrade() -> None:
    """인덱스 · 컬럼 제거 — 파생값이라 원본 데이터는 그대로다."""
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_column(TABLE, COLUMN)
