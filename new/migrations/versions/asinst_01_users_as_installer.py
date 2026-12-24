"""ASINST-01: AS 담당 기사님 따로 지정 — users.as_installer(참 = AS 담당)

Revision ID: asinst_01
Revises: remake_00
Create Date: 2026-12-16

설계 정본: ``docs/specs/2026-12-16-as-installer-as-tab_SPEC.md`` §1(사장님 2026-12-16 "사용자 관리에서 시공 > AS 담당을
체크 할 수 있게 신설"). 생산 반장 칸(``prodlead_01``)과 같은 꼴 — 시공팀 계정에서 관리자가 체크한 사람만 AS 담당이다.

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 칸을 모르고 그대로 돈다):
  칸 더하기 ``as_installer`` Boolean NULL 허용 — 기본값 · 색인 · 채우기 없음(PG 는 표를 다시 쓰지 않는다, 잠금 짧음).
  김대수 님 체크는 사장님이 관리자 화면에서 직접 하신다.

downgrade = 칸 지움(다른 칸은 그대로). 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다.
server_default 없음 — migration_chain 지문(models.py ↔ 마이그레이션 재생) 정합.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'asinst_01'
down_revision: Union[str, None] = 'remake_00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'users'
COLUMN = 'as_installer'


def upgrade() -> None:
    """칸 더하기(채우기 없음)."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.Boolean(), nullable=True))


def downgrade() -> None:
    """칸 지움(다른 칸은 그대로)."""
    op.drop_column(TABLE, COLUMN)
