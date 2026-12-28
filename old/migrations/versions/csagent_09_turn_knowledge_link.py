"""CSAGENT-09: 사례가 기댄 지식 — cs_agent_turns 칸 하나(knowledge_link)와 부분 색인

Revision ID: csagent_09
Revises: instpay_01_entry_pick_kinds
Create Date: 2026-12-12

설계 정본: docs/plans/2026-12-12-case-to-knowledge-link-design.md (사장님 12-12 승인).

* ``cs_agent_turns.knowledge_link`` — 이 사례가 기댄 지식 한 줄. ``{"v", "key", "conf", "at", "topic"}``.
  비어 있는 칸만 더해 옛 줄은 그대로(NULL)다.
* ``ix_cs_agent_turns_knowledge_key`` — ``(knowledge_link ->> 'key')`` 부분 색인(칸이 채워진 줄만).
  지식 키별 받침 상담 수를 셀 때 쓴다. PostgreSQL 전용이다(SQLite 레인은 건너뛴다).

``downgrade()`` 는 색인과 칸을 지운다(고른 지식 연결이 사라진다 — 무손실 아님, 사례 줄은 그대로).
DDL 은 models.py ``CsAgentTurn`` 과 같다(시험이 견준다). models 를 import 하지 않는다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'csagent_09'
down_revision: Union[str, None] = 'instpay_01_entry_pick_kinds'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TURNS = 'cs_agent_turns'
INDEX = 'ix_cs_agent_turns_knowledge_key'

CREATE_SQL = f"""
CREATE INDEX IF NOT EXISTS {INDEX}
    ON {TURNS} ((knowledge_link ->> 'key'))
    WHERE knowledge_link IS NOT NULL
"""


def upgrade() -> None:
    """칸을 더하고, PostgreSQL 이면 부분 색인도 만든다."""
    bind = op.get_bind()
    type_ = postgresql.JSONB() if bind.dialect.name == 'postgresql' else sa.JSON()
    op.add_column(TURNS, sa.Column('knowledge_link', type_, nullable=True))
    if bind.dialect.name == 'postgresql':
        op.execute(sa.text(CREATE_SQL))


def downgrade() -> None:
    """만든 역순 — 색인, 칸."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute(sa.text(f'DROP INDEX IF EXISTS {INDEX}'))
    op.drop_column(TURNS, 'knowledge_link')
