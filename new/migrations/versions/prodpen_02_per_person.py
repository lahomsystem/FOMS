"""PRODPEN-02: 생산 도면 펜 기록을 사람마다 한 줄로 — owner_user_id · owner_name 칸 + 유일 제약을 (주문, 도면, 사람)으로

Revision ID: prodpen_02_per_person
Revises: searchtext_00
Create Date: 2026-12-19

설계 정본: ``docs/specs/2026-12-19-tablet-pen-final-and-per-person-notes_SPEC.md`` §3-1 · §3-2.

upgrade:

1. ``production_drawing_notes`` 에 칸 둘 — ``owner_user_id``(FK ``users.id``, 처음엔 NULL 허용) · ``owner_name``(String 120).
2. 옛 줄 채우기: ``owner_user_id = COALESCE(updated_by_user_id, created_by_user_id)``, ``owner_name = updated_by_name``.
   둘 다 비어 주인을 알 수 없는 줄은 이름 단추에 올릴 수 없어 지운다(지운 수는 마이그레이션 로그에 남긴다).
3. ``owner_user_id`` 를 NOT NULL 로.
4. 유일 제약 ``uq_production_drawing_notes_order_key (order_id, drawing_key)`` 를 지우고
   ``uq_production_drawing_notes_order_key_owner (order_id, drawing_key, owner_user_id)`` 를 만든다.
   앞머리가 ``order_id`` 라 ``order_id IN (…)`` 읽기 색인을 그대로 겸한다(새 색인 없음).

FK 지움 규칙은 따로 주지 않는다(NO ACTION) — 승인 대기 사용자를 지우는 길 하나뿐이고 그 사용자는 펜 기록을 쓸 수 없다.
스위치(``FOMS_PRODUCTION_PEN_RECORD``)와 상관없이 올라간다. 옛 쓰기 코드는 새 칸을 모르고 INSERT 하므로 NOT NULL 이 된 뒤에는
새 코드(2단계)가 함께 나가야 한다.

downgrade: 같은 (order_id, drawing_key) 에 줄이 여럿이면 ``updated_at`` 이 가장 늦은 줄(같으면 id 큰 줄)만 남기고 지운다. 지운
줄의 첨부(남긴 줄이 쓰는 첨부는 제외)는 ``deleted_at`` 만 채운다(저장소 파일은 둔다). 그 뒤 새 제약을 지우고 옛 제약을 되살린 다음
칸 둘을 지운다. 사람마다 쓴 기록은 마지막 한 장만 남는다(무손실 아님).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다(표 · 칸 · 제약 이름 리터럴). DDL 은 models.py
``ProductionDrawingNote`` 와 같다 — PG 시험 ``tests/postgres/test_production_pen_record_pg.py`` · ``tests/postgres/test_migration_chain.py``.
"""
import logging
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'prodpen_02_per_person'
down_revision: Union[str, None] = 'searchtext_00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'production_drawing_notes'
OLD_UNIQUE = 'uq_production_drawing_notes_order_key'
NEW_UNIQUE = 'uq_production_drawing_notes_order_key_owner'
OWNER_FK = 'production_drawing_notes_owner_user_id_fkey'  # create_all 이 짓는 이름과 같다(PG 왕복 지문 정합)

_log = logging.getLogger('alembic.runtime.migration')


def upgrade() -> None:
    """칸 둘 더하기 → 옛 줄 채우기 → 주인 없는 줄 지우기 → NOT NULL → 유일 제약 바꾸기."""
    with op.batch_alter_table(TABLE) as batch:  # SQLite 는 칸 + FK 를 batch 로만 더한다(PG 는 ALTER 그대로)
        batch.add_column(sa.Column('owner_user_id', sa.Integer(), sa.ForeignKey('users.id', name=OWNER_FK), nullable=True))
        batch.add_column(sa.Column('owner_name', sa.String(length=120), nullable=True))

    bind = op.get_bind()
    bind.execute(sa.text(
        f"UPDATE {TABLE} SET owner_user_id = COALESCE(updated_by_user_id, created_by_user_id), "
        "owner_name = updated_by_name"))
    removed = bind.execute(sa.text(f"DELETE FROM {TABLE} WHERE owner_user_id IS NULL")).rowcount
    _log.info('PRODPEN-02: 주인을 알 수 없어 지운 펜 기록 %s줄', removed)

    with op.batch_alter_table(TABLE) as batch:
        batch.alter_column('owner_user_id', existing_type=sa.Integer(), nullable=False)
        batch.drop_constraint(OLD_UNIQUE, type_='unique')
        batch.create_unique_constraint(NEW_UNIQUE, ['order_id', 'drawing_key', 'owner_user_id'])


def downgrade() -> None:
    """도면마다 가장 늦게 저장한 한 줄만 남기고 옛 제약으로 돌아간 뒤 칸 둘을 지운다."""
    bind = op.get_bind()
    keepers = (
        f"SELECT n.id FROM {TABLE} n WHERE n.id = ("
        f"SELECT m.id FROM {TABLE} m WHERE m.order_id = n.order_id AND m.drawing_key = n.drawing_key "
        "ORDER BY m.updated_at DESC, m.id DESC LIMIT 1)"
    )
    bind.execute(sa.text(
        "UPDATE order_attachments SET deleted_at = CURRENT_TIMESTAMP "
        "WHERE deleted_at IS NULL AND id IN ("
        f"SELECT d.attachment_id FROM {TABLE} d WHERE d.attachment_id IS NOT NULL AND d.id NOT IN ({keepers})) "
        f"AND id NOT IN (SELECT k.attachment_id FROM {TABLE} k WHERE k.attachment_id IS NOT NULL AND k.id IN ({keepers}))"))
    removed = bind.execute(sa.text(f"DELETE FROM {TABLE} WHERE id NOT IN ({keepers})")).rowcount
    _log.info('PRODPEN-02 downgrade: 사람마다 쓴 펜 기록 %s줄을 지움(도면마다 가장 늦은 한 줄만 남김)', removed)

    with op.batch_alter_table(TABLE) as batch:
        batch.drop_constraint(NEW_UNIQUE, type_='unique')
        batch.create_unique_constraint(OLD_UNIQUE, ['order_id', 'drawing_key'])
        batch.drop_column('owner_name')
        batch.drop_column('owner_user_id')  # FK 도 칸과 함께 사라진다
