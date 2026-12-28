"""MENUCHOICE-01: 팀별 · 사람별 보이는 메뉴 고르기 — users.menu_choice(사람이 팀 기본 메뉴에 더하고 뺀 줄)

Revision ID: menuchoice_01
Revises: prodpen_02_per_person
Create Date: 2026-12-20

설계 정본: ``docs/specs/2026-12-20-team-menu-choice_SPEC.md`` §6.

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 칸을 모르고 그대로 돈다):
  칸 더하기 ``menu_choice`` NULL 허용 — 기본값 · 색인 · 채우기 없음(PG 는 표를 다시 쓰지 않는다, 잠금 짧음).
  NULL 이면 팀 기본 메뉴 그대로다. 팀 기본값은 ``system_settings`` 줄이 없어도 돌아가므로 채워 넣지 않는다.

downgrade: 칸을 지운다(사람마다 따로 고른 메뉴는 사라지고 모두 팀 기본 메뉴를 따른다).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py ``User.menu_choice`` 와 같다
(``users.notification_off`` 와 같은 꼴 — PostgreSQL 은 JSONB, SQLite 시험 레인은 JSON). server_default 없음 — migration_chain 지문 정합.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'menuchoice_01'
down_revision: Union[str, None] = 'prodpen_02_per_person'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'users'
COLUMN = 'menu_choice'
# models.User.menu_choice 와 같은 꼴을 리터럴로(모델 import 금지 — 상수 동결).
JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    """사람이 팀 기본 메뉴에 더하고 뺀 줄 칸을 더한다(NULL = 팀 기본 메뉴 그대로)."""
    op.add_column(TABLE, sa.Column(COLUMN, JSON_TYPE, nullable=True))


def downgrade() -> None:
    """칸을 지운다."""
    op.drop_column(TABLE, COLUMN)
