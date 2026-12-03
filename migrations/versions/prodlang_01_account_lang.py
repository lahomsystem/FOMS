"""PRODLANG-01: 생산 화면 영어 보기 — 계정 칸 하나(users.production_lang)

Revision ID: prodlang_01_account_lang
Revises: proddefect_01_board
Create Date: 2026-12-03

설계 정본: ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-5(사장님 2026-12-03 답 255 "승인 — 만들기 시작").

upgrade:

``users.production_lang`` String(8) NULL 허용 — 생산 화면 언어. ``'en'`` 만 영어, NULL = 한글(한글을 고르면 비운다).
기본값 · 색인 · 채우기 없음(PG 는 표를 다시 쓰지 않는다 — 메타만 바뀜, 잠금 짧음). 펜 기록 칸(``prodpen_01``)과 같은 꼴.

스위치(``FOMS_PRODUCTION_LANG``)와 상관없이 올라간다 — 옛 코드는 칸을 모르고 그대로 돈다(마이그레이션 먼저 → 코드).
downgrade 는 칸을 지운다. 그 사이 계정에 적힌 언어는 사라진다(모두 한글로 돌아간다).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다(표 · 칸 이름 리터럴). DDL 은 models.py ``User.production_lang`` 와
같다 — SQLite 왕복 시험 ``tests/domains/test_production_lang_account.py``.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'prodlang_01_account_lang'
down_revision: Union[str, None] = 'proddefect_01_board'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

USERS = 'users'
COLUMN = 'production_lang'


def upgrade() -> None:
    """계정 칸 하나 — 글 8자, NULL 허용."""
    op.add_column(USERS, sa.Column(COLUMN, sa.String(length=8), nullable=True))


def downgrade() -> None:
    """칸 지우기(적힌 언어는 사라진다 — 모두 한글)."""
    op.drop_column(USERS, COLUMN)
