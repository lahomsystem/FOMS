"""PRODMAT-00: 도면별 자재 입력 — 자재 목록 · 도면 장별 사용 기록 · '자재 없음' 표지 표 셋 + 첫 자료 5줄

Revision ID: prodmat_00
Revises: notiffacts_01
Create Date: 2026-12-17

설계 정본: ``docs/specs/2026-12-17-production-materials_SPEC.md`` §3.

upgrade(새 표 셋 — 옛 코드는 모르고 그대로 돈다):

1. ``production_materials`` — 본사 자재 목록(프리셋). 켜진 줄끼리 이름이 겹치지 않는 부분 유일 색인
   ``uq_production_materials_active_name``(``lower(regexp_replace(name, '\\s', '', 'g'))`` WHERE active, PG 전용).
2. ``production_material_uses`` — 주문 · 도면 장(ident)마다 넣은 자재 한 줄. 이름 · 종류 · 단위 스냅샷.
3. ``production_material_none`` — "이 도면은 자재 없음" 표지, 기본키 ``(order_id, drawing_ident)``.
4. 자재 목록 첫 자료 5줄(사장님 원문): ``18T MDF`` · ``15T PB`` · ``18T PB`` · ``2.7 MDF``(판재 · 장 · 늘 보임) · ``기타``(기타 · 장 · 늘 보임).
   모델 번호는 비운 채로 넣는다. 이미 같은 이름이 있으면 넣지 않는다(재실행 안전).

downgrade = 표 셋 지우기(자재 기록 · 목록은 사라진다). 마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다.
DDL 은 models.py ``ProductionMaterial`` · ``ProductionMaterialUse`` · ``ProductionMaterialNone`` 과 같다(migration_chain 지문).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'prodmat_00'
down_revision: Union[str, None] = 'notiffacts_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MATERIALS = 'production_materials'
USES = 'production_material_uses'
NONE_TABLE = 'production_material_none'
NAME_UNIQUE = 'uq_production_materials_active_name'
NAME_UNIQUE_SQL = (
    f"CREATE UNIQUE INDEX IF NOT EXISTS {NAME_UNIQUE} "
    "ON production_materials (lower(regexp_replace(name, '\\s', '', 'g'))) WHERE active"
)
CATEGORY_CHECK_SQL = "category IN ('BOARD','EDGE','GLASS','HARDWARE','ETC')"
UNIT_CHECK_SQL = "unit IN ('장','m','개','롤','통')"

# 첫 자료 — (이름, 종류). 모두 단위 '장' · 늘 보임 · 모델 번호 없음. 순서는 적힌 차례.
SEED_ROWS = (
    ('18T MDF', 'BOARD'),
    ('15T PB', 'BOARD'),
    ('18T PB', 'BOARD'),
    ('2.7 MDF', 'BOARD'),
    ('기타', 'ETC'),
)


def _big_id() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer, 'sqlite')


def _user_fk(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    """표 셋 만들기 → 부분 유일 색인(PG) → 첫 자료 5줄."""
    op.create_table(
        MATERIALS,
        sa.Column('id', _big_id(), primary_key=True),
        sa.Column('name', sa.String(length=40), nullable=False),
        sa.Column('category', sa.String(length=16), nullable=False),
        sa.Column('unit', sa.String(length=8), nullable=False),
        sa.Column('models', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'),
                  nullable=False, server_default=sa.text("'[]'")),
        sa.Column('pinned', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('sort_order', sa.Integer(), nullable=False),
        _user_fk('updated_by_user_id'),
        sa.Column('updated_by_name', sa.String(length=120), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(CATEGORY_CHECK_SQL, name='ck_production_materials_category'),
        sa.CheckConstraint(UNIT_CHECK_SQL, name='ck_production_materials_unit'),
    )
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text(NAME_UNIQUE_SQL))

    op.create_table(
        USES,
        sa.Column('id', _big_id(), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False),
        sa.Column('drawing_ident', sa.String(length=520), nullable=False),
        sa.Column('drawing_key', sa.String(length=500), nullable=False),
        sa.Column('material_id', _big_id(), sa.ForeignKey('production_materials.id', ondelete='SET NULL'), nullable=True),
        sa.Column('material_name', sa.String(length=40), nullable=False),
        sa.Column('category', sa.String(length=16), nullable=False),
        sa.Column('unit', sa.String(length=8), nullable=False),
        sa.Column('model_no', sa.String(length=40), nullable=True),
        sa.Column('qty', sa.Numeric(8, 1), nullable=False),
        sa.Column('factory', sa.SmallInteger(), nullable=False),
        _user_fk('created_by_user_id'),
        sa.Column('created_by_name', sa.String(length=120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        _user_fk('updated_by_user_id'),
        sa.Column('updated_by_name', sa.String(length=120), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('qty > 0', name='ck_production_material_uses_qty'),
        sa.CheckConstraint('factory IN (1, 2)', name='ck_production_material_uses_factory'),
    )
    op.create_index('ix_production_material_uses_order_ident', USES, ['order_id', 'drawing_ident'])
    op.create_index('ix_production_material_uses_material', USES, ['material_id'])
    op.create_index('ix_production_material_uses_updated_at', USES, ['updated_at'])

    op.create_table(
        NONE_TABLE,
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('drawing_ident', sa.String(length=520), primary_key=True),
        sa.Column('drawing_key', sa.String(length=500), nullable=False),
        sa.Column('factory', sa.SmallInteger(), nullable=False),
        _user_fk('by_user_id'),
        sa.Column('by_name', sa.String(length=120), nullable=True),
        sa.Column('at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint('factory IN (1, 2)', name='ck_production_material_none_factory'),
    )

    bind = op.get_bind()
    for order, (name, category) in enumerate(SEED_ROWS, start=1):
        exists = bind.execute(sa.text(f"SELECT 1 FROM {MATERIALS} WHERE name = :n"), {'n': name}).first()
        if exists:
            continue
        bind.execute(
            sa.text(
                f"INSERT INTO {MATERIALS} (name, category, unit, models, pinned, active, sort_order) "
                "VALUES (:n, :c, '장', '[]', :p, :a, :o)"
            ),
            {'n': name, 'c': category, 'p': True, 'a': True, 'o': order * 10},
        )


def downgrade() -> None:
    """표 셋 지우기(사용 기록 → 표지 → 목록 차례). 쌓인 자재 기록은 사라진다."""
    op.drop_table(NONE_TABLE)
    op.drop_index('ix_production_material_uses_updated_at', table_name=USES)
    op.drop_index('ix_production_material_uses_material', table_name=USES)
    op.drop_index('ix_production_material_uses_order_ident', table_name=USES)
    op.drop_table(USES)
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text(f'DROP INDEX IF EXISTS {NAME_UNIQUE}'))
    op.drop_table(MATERIALS)
