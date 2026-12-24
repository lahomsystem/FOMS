"""PRODPART-04: 재단 '기본'과 작업을 같이 — production_part_marks 에 '기본 누른 사람' 칸 셋

Revision ID: prodpart_04_basic_by
Revises: prodinsp_01_photos
Create Date: 2026-12-23

재단 도면 한 장에서 한 사람이 [기본]을 누른 뒤에도(또는 누르기 전에도) 다른 사람이 같은 장의 조립장 · 커스텀장을 재단한다(사장님
2026-12-23 "기본 여부와 상관없이 같이 작업 시작"). 상태 칸은 하나라 작업이 시작되면 ``NEED`` 가 되고 '기본'을 누른 사람이 사라졌다 —
그 사람을 따로 적는다.

upgrade: ``basic_by_user_id``(users FK, SET NULL) · ``basic_by_name`` · ``basic_at`` — 모두 NULL 허용, 채우기 없음. 옛 ``BASIC`` 줄은
비워 둔다(읽을 때 ``done_by_*`` 를 기본 누른 사람으로 본다). 칸을 더하기만 하므로 **마이그레이션 먼저 → 코드** 차례로 올려도 옛 코드가 돈다.

downgrade: 칸 셋을 지운다. 작업 중이던 줄은 '기본' 누른 사람 기록만 잃는다(작업하는 사람 · 완료 기록은 그대로).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py ``ProductionPartMark`` 와 같다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'prodpart_04_basic_by'
down_revision: Union[str, None] = 'prodinsp_01_photos'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'production_part_marks'
USER_COLUMN = 'basic_by_user_id'
USER_FK = 'production_part_marks_basic_by_user_id_fkey'


def upgrade() -> None:
    """'기본' 누른 사람 · 이름 · 때(모두 NULL 허용)."""
    with op.batch_alter_table(TABLE) as batch:
        batch.add_column(sa.Column(USER_COLUMN, sa.Integer(), nullable=True))
        batch.add_column(sa.Column('basic_by_name', sa.String(length=120), nullable=True))
        batch.add_column(sa.Column('basic_at', sa.DateTime(), nullable=True))
        batch.create_foreign_key(USER_FK, 'users', [USER_COLUMN], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    """칸 셋을 지운다."""
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint(USER_FK, type_='foreignkey')
        batch.drop_column('basic_at')
        batch.drop_column('basic_by_name')
        batch.drop_column(USER_COLUMN)
