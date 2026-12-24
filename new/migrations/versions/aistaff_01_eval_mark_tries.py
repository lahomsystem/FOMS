"""AISTAFF-01: 'AI 시험' 채점 표 칸 셋 — 채점 까닭 · 표 목록 · 둘째 풀이부터의 기록

Revision ID: aistaff_01
Revises: csagent_09
Create Date: 2026-12-14

설계 정본: docs/specs/2026-12-14-ai-eval-noise-fixes_SPEC.md 2.1 · 2.2.

* ``ai_staff_eval_marks.judge_why`` — 첫 풀이의 판정 까닭(가림 검사를 지난 200자 이내 글).
* ``ai_staff_eval_marks.judge_votes`` — 판정 표 목록(예 ``pass,fail_conflict,pass``).
* ``ai_staff_eval_marks.tries`` — 둘째 풀이부터 ``[{code, votes, why, handoff_reason, draft}]``.

셋 다 비울 수 있고 더하기만 한다 — 옛 줄은 그대로(NULL)이고 서버 기본값도 없다.

``downgrade()`` 는 칸 셋을 지운다(남긴 까닭 · 풀이 기록이 사라진다 — 무손실 아님, 채점 줄은 그대로).
DDL 은 models.py ``AiStaffEvalMark`` 와 같다(시험이 견준다). models 를 import 하지 않는다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'aistaff_01'
down_revision: Union[str, None] = 'csagent_09'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'ai_staff_eval_marks'


def upgrade() -> None:
    """칸 셋을 더한다(PostgreSQL 이면 JSONB, 아니면 JSON)."""
    bind = op.get_bind()
    tries_type = postgresql.JSONB() if bind.dialect.name == 'postgresql' else sa.JSON()
    op.add_column(TABLE, sa.Column('judge_why', sa.Text(), nullable=True))
    op.add_column(TABLE, sa.Column('judge_votes', sa.String(length=64), nullable=True))
    op.add_column(TABLE, sa.Column('tries', tries_type, nullable=True))


def downgrade() -> None:
    """만든 역순으로 칸을 지운다."""
    op.drop_column(TABLE, 'tries')
    op.drop_column(TABLE, 'judge_votes')
    op.drop_column(TABLE, 'judge_why')
