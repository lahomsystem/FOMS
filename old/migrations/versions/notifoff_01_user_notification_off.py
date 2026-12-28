"""NOTIFOFF-01: 사용자마다 받을 알림 고르기 — users.notification_off(끈 알림 줄 이름 목록)

Revision ID: notifoff_01
Revises: prodmat_00
Create Date: 2026-12-18

설계 정본: ``docs/specs/2026-12-18-user-notification-choice_SPEC.md`` §3.

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 이 칸을 모르고 그대로 돈다):
  칸 더하기 ``notification_off`` NULL 허용 — 기본값 · 색인 · 채우기 없음(PG 는 표를 다시 쓰지 않는다, 잠금 짧음).
  NULL 이면 다 받는다(지금과 같다).

downgrade: 칸을 지운다(관리자가 끈 알림 목록은 사라지고 모두 다시 받는다).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py ``User.notification_off`` 와 같다
(``users.production_parts`` 와 같은 꼴 — PostgreSQL 은 JSONB, SQLite 시험 레인은 JSON). server_default 없음 — migration_chain 지문 정합.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'notifoff_01'
down_revision: Union[str, None] = 'prodmat_00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'users'
COLUMN = 'notification_off'
# models.User.notification_off 와 같은 꼴을 리터럴로(모델 import 금지 — 상수 동결).
JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    """끈 알림 줄 이름 목록 칸을 더한다(NULL = 다 받음)."""
    op.add_column(TABLE, sa.Column(COLUMN, JSON_TYPE, nullable=True))


def downgrade() -> None:
    """칸을 지운다."""
    op.drop_column(TABLE, COLUMN)
