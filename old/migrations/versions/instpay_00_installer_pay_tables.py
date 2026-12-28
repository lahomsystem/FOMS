"""INSTPAY-00: 설치 시공비 — 줄 입력 · 사람별 달 명세 · 거리 기억 표 셋

Revision ID: instpay_00_installer_pay_tables
Revises: regional_missing_00
Create Date: 2026-12-09

설계 정본: ``docs/specs/2026-12-09-installer-pay_SPEC.md`` §5.2.3 ~ §5.2.5 · §5.2.7.

* ``installer_pay_entries`` — 추가 금액 · 직접 고침 · 시공비 없음 확정 · AS 방문 확정. 행은 고쳐 쓰지 않고 무효로 돌린 뒤 새로
  넣는다. 살아 있는 고침은 한 줄에 하나뿐이라 부분 유일 색인 넷(``uq_installer_pay_entries_*``)을 둔다. 주문 FK 는
  ``ondelete='CASCADE'``.
* ``installer_pay_statements`` — (달, 기사님)마다 한 행. '확인 끝' 지문과 마감 사본(합계 · 세금 · 줄 JSON).
* ``installer_pay_distances`` — (본사 좌표 지문, 현장 주소 지문)마다 잰 거리(미터) · 잰 결과 종류.

표 신설뿐이고 기존 자료는 건드리지 않는다. ``downgrade()`` 는 표 셋을 지운다. DDL 은 models.py 의 ``InstallerPayEntry`` ·
``InstallerPayStatement`` · ``InstallerPayDistance`` 와 같다. 설정(단가표 · 분류 규칙 · 기사님)은 새 표 없이
``system_settings`` 한 줄(``installer_pay_settings``)에 둔다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'instpay_00_installer_pay_tables'
down_revision: Union[str, None] = 'regional_missing_00'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')

_UNIQUE_INDEXES = (
    ('uq_installer_pay_entries_item_override', ['work_date', 'worker_key', 'order_id', 'item_ref'],
     "kind = 'OVERRIDE' AND override_target = 'ITEM' AND voided_at IS NULL"),
    ('uq_installer_pay_entries_day_override', ['work_date', 'worker_key', 'override_target'],
     "kind = 'OVERRIDE' AND override_target IN ('FILL','FREIGHT') AND voided_at IS NULL"),
    ('uq_installer_pay_entries_dismiss', ['work_date', 'order_id', 'item_ref', 'issue_kind'],
     "kind = 'DISMISS' AND voided_at IS NULL"),
    ('uq_installer_pay_entries_as_visit', ['work_date', 'order_id', 'worker_key'],
     "kind = 'AS_VISIT' AND voided_at IS NULL"),
)


def _create_entries() -> None:
    """installer_pay_entries 표와 색인."""
    op.create_table(
        'installer_pay_entries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('kind', sa.String(12), nullable=False),
        sa.Column('override_target', sa.String(8), nullable=True),
        sa.Column('as_item_key', sa.String(64), nullable=True),
        sa.Column('issue_kind', sa.String(32), nullable=True),
        sa.Column('snapshot', _JSON, nullable=True),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('worker_key', sa.String(80), nullable=True),
        sa.Column('worker_name', sa.String(80), nullable=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), nullable=True),
        sa.Column('item_ref', sa.String(64), nullable=True),
        sa.Column('extra_key', sa.String(64), nullable=True),
        sa.Column('qty', sa.Numeric(10, 2), nullable=True),
        sa.Column('unit_price', sa.BigInteger(), nullable=True),
        sa.Column('override_mode', sa.String(12), nullable=True),
        sa.Column('override_rate', sa.BigInteger(), nullable=True),
        sa.Column('override_units', sa.Numeric(10, 2), nullable=True),
        sa.Column('amount', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('auto_amount', sa.BigInteger(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('voided_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('voided_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint("kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT')", name='ck_installer_pay_entries_kind'),
        sa.CheckConstraint("override_target IS NULL OR override_target IN ('ITEM','FILL','FREIGHT')",
                           name='ck_installer_pay_entries_target'),
        sa.CheckConstraint("override_mode IS NULL OR override_mode IN ('AMOUNT','RATE_UNITS')",
                           name='ck_installer_pay_entries_mode'),
        sa.CheckConstraint("kind <> 'OVERRIDE' OR override_target IS NOT NULL",
                           name='ck_installer_pay_entries_override_target'),
        sa.CheckConstraint("override_target IS NULL OR override_target = 'ITEM' OR (order_id IS NULL AND item_ref IS NULL)",
                           name='ck_installer_pay_entries_day_value'),
        sa.CheckConstraint('amount >= 0', name='ck_installer_pay_entries_amount'),
        sa.CheckConstraint("kind <> 'OVERRIDE' OR override_target = 'ITEM' OR worker_key IS NOT NULL",
                           name='ck_installer_pay_entries_day_worker'),
        sa.CheckConstraint("kind <> 'DISMISS' OR (order_id IS NOT NULL AND item_ref IS NOT NULL)",
                           name='ck_installer_pay_entries_dismiss_ref'),
    )
    op.create_index('ix_installer_pay_entries_work_date', 'installer_pay_entries', ['work_date'])
    op.create_index('ix_installer_pay_entries_order_id', 'installer_pay_entries', ['order_id'])
    for name, columns, where in _UNIQUE_INDEXES:
        where_sql = sa.text(where)
        op.create_index(name, 'installer_pay_entries', columns, unique=True,
                        postgresql_where=where_sql, sqlite_where=where_sql)


def _create_statements() -> None:
    """installer_pay_statements 표."""
    op.create_table(
        'installer_pay_statements',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('month', sa.String(7), nullable=False),
        sa.Column('worker_key', sa.String(80), nullable=False),
        sa.Column('worker_name', sa.String(80), nullable=False),
        sa.Column('checked_at', sa.DateTime(), nullable=True),
        sa.Column('checked_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('checked_fingerprint', sa.String(64), nullable=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('status', sa.String(8), nullable=False, server_default='OPEN'),
        sa.Column('closed_at', sa.DateTime(), nullable=True),
        sa.Column('closed_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('paid_at', sa.DateTime(), nullable=True),
        sa.Column('paid_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('paid_log', _JSON, nullable=False, server_default=sa.text("'[]'")),
        sa.Column('reopen_log', _JSON, nullable=False, server_default=sa.text("'[]'")),
        sa.Column('gross', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('tax_income', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('tax_local', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('vat', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('net', sa.BigInteger(), nullable=False, server_default=sa.text('0')),
        sa.Column('tax_type', sa.String(16), nullable=True),
        sa.Column('lines', _JSON, nullable=False, server_default=sa.text("'[]'")),
        sa.Column('settings_version', sa.Integer(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('OPEN','CLOSED','PAID')", name='ck_installer_pay_statements_status'),
        sa.UniqueConstraint('month', 'worker_key', name='uq_installer_pay_statements_month_worker'),
    )


def _create_distances() -> None:
    """installer_pay_distances 표."""
    op.create_table(
        'installer_pay_distances',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('origin_key', sa.String(64), nullable=False),
        sa.Column('address_hash', sa.String(64), nullable=False),
        sa.Column('distance_m', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(12), nullable=False, server_default='OK'),
        sa.Column('manual_km', sa.Numeric(7, 1), nullable=True),
        sa.Column('manual_by_user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('manual_reason', sa.Text(), nullable=True),
        sa.Column('prev_distance_m', sa.Integer(), nullable=True),
        sa.Column('priority', sa.String(16), nullable=False, server_default='RECOMMEND'),
        sa.Column('measured_at', sa.DateTime(), nullable=True),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('OK','ROUTE_FAIL','RETRY','MANUAL','REFRESH')",
                           name='ck_installer_pay_distances_status'),
        sa.CheckConstraint('distance_m IS NULL OR distance_m >= 0', name='ck_installer_pay_distances_distance'),
        sa.CheckConstraint('manual_km IS NULL OR manual_km >= 0', name='ck_installer_pay_distances_manual_km'),
        sa.UniqueConstraint('origin_key', 'address_hash', name='uq_installer_pay_distances_origin_address'),
    )


def upgrade() -> None:
    """표 셋 만들기."""
    _create_entries()
    _create_statements()
    _create_distances()


def downgrade() -> None:
    """표 셋을 지운다(색인은 표와 함께 사라진다)."""
    op.drop_table('installer_pay_distances')
    op.drop_table('installer_pay_statements')
    for name, _columns, _where in _UNIQUE_INDEXES:
        op.drop_index(name, table_name='installer_pay_entries')
    op.drop_index('ix_installer_pay_entries_order_id', table_name='installer_pay_entries')
    op.drop_index('ix_installer_pay_entries_work_date', table_name='installer_pay_entries')
    op.drop_table('installer_pay_entries')
