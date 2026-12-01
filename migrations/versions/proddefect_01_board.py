"""PRODDEFECT-01: 생산 불량 모아 보기 — 불량 한 건 한 줄 표 production_defects + 옛 불량 사건 옮기기

Revision ID: proddefect_01_board
Revises: prodpen_01_pen_record
Create Date: 2026-12-01

설계 정본: ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §3-3 · §3-6(사장님 답 137 "이대로 만들기").

upgrade:

1. ``production_defects`` 표 — 주문(FK CASCADE) 하나에 여러 줄. 사유(CHECK 넷) · 알린 사람(FK SET NULL) · 그때 이름 · 역할 ·
   손님 · 품목 · 공장 · 알린 때 · 처리 표시(③ · ②단계에서 채움) · 메모 · 사진 첨부(FK SET NULL).
   UNIQUE ``event_id``(옛 사건 옮기기 두 번 막기) · UNIQUE ``request_key``(같은 요청 다시 오기). 색인 ``reported_at`` · ``order_id``.
   빈 표라 CONCURRENTLY · advisory lock 이 필요 없다.
2. 옛 불량 옮기기 — ``order_events`` 의 ``PRODUCTION_DEFECT_REPORTED`` 가운데 주문이 아직 있는(FK) 사건을 한 줄씩 옮긴다:
   사유 · 사람 번호(사람 표에 있을 때만) · 이름(사람 표에서) · 시각 · ``event_id`` · 손님 이름(``orders.customer_name``).
   품목 · 공장 · 역할은 비워 둔다(화면은 첫 화면 행이 있으면 그 값을 쓴다). 이미 옮긴 사건(``event_id``)은 건너뛰어 두 번 돌려도
   줄이 그대로다. 사유가 넷 밖인 사건은 옮기지 않는다(알리기 API 가 늘 넷만 받아 왔다 — CHECK 를 어기는 줄을 만들지 않는다).

스위치(``FOMS_PRODUCTION_DEFECT_BOARD``)와 상관없이 올라간다 — 옛 코드는 표를 모르고 그대로 돈다(마이그레이션 먼저 → 코드).
downgrade 는 표를 지운다. 그 사이 쌓인 줄은 사라진다(사건 · 주문 안 기록 · 감사는 그대로 남는다).

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다(표 · 칸 · 제약 이름 리터럴). DDL 은 models.py
``ProductionDefect`` 와 같다 — SQLite 시험 ``tests/domains/test_production_defect_board_base.py``,
PG 왕복 · 제약 ``tests/postgres/test_production_defect_board_pg.py`` · ``tests/postgres/test_migration_chain.py``.
"""
import json
from typing import Any, Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'proddefect_01_board'
down_revision: Union[str, None] = 'prodpen_01_pen_record'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'production_defects'
REASONS = ('자재 불량', '가공 오류', '파손', '기타')
REASON_CHECK = "reason IN ('자재 불량', '가공 오류', '파손', '기타')"
EVENT_TYPE = 'PRODUCTION_DEFECT_REPORTED'
UNIQUE_EVENT = 'uq_production_defects_event_id'
UNIQUE_REQUEST = 'uq_production_defects_request_key'
INDEXES = (('ix_production_defects_reported_at', 'reported_at'), ('ix_production_defects_order_id', 'order_id'))


def _user_fk_column(name: str) -> sa.Column:
    """사용자를 가리키는 NULL 칸(사용자가 지워지면 NULL — 이름 스냅샷은 남는다)."""
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def _create_table() -> None:
    """표 + 제약 + 색인."""
    op.create_table(
        TABLE,
        sa.Column('id', sa.BigInteger().with_variant(sa.Integer, 'sqlite'), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_id', sa.Integer(), nullable=True),
        sa.Column('request_key', sa.String(length=32), nullable=True),
        sa.Column('reason', sa.String(length=16), nullable=False),
        sa.Column('memo', sa.String(length=200), nullable=True),
        sa.Column('attachment_id', sa.Integer(), sa.ForeignKey('order_attachments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('factory', sa.SmallInteger(), nullable=True),
        sa.Column('customer_name', sa.String(length=120), nullable=True),
        sa.Column('product_label', sa.String(length=200), nullable=True),
        _user_fk_column('reported_by_user_id'),
        sa.Column('reported_by_name', sa.String(length=120), nullable=True),
        sa.Column('reported_by_label', sa.String(length=40), nullable=True),
        sa.Column('reported_at', sa.DateTime(), nullable=False),
        _user_fk_column('resolved_by_user_id'),
        sa.Column('resolved_by_name', sa.String(length=120), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('event_id', name=UNIQUE_EVENT),
        sa.UniqueConstraint('request_key', name=UNIQUE_REQUEST),
        sa.CheckConstraint(REASON_CHECK, name='ck_production_defects_reason'),
    )
    for name, column in INDEXES:
        op.create_index(name, TABLE, [column])


def _reason_of(payload: Any) -> str:
    """사건 내용 → 사유 글(PG 는 dict, SQLite 는 JSON 글로 온다). 읽을 수 없으면 ''."""
    if isinstance(payload, (str, bytes)):
        try:
            payload = json.loads(payload)
        except ValueError:
            return ''
    return str(payload.get('reason') or '') if isinstance(payload, dict) else ''


def backfill(bind: Any) -> int:
    """옛 ``PRODUCTION_DEFECT_REPORTED`` 사건 → 표 한 줄씩(이미 옮긴 사건 · 지운 주문 · 넷 밖 사유는 건너뜀).

    Args:
        bind: 마이그레이션 연결.

    Returns:
        새로 넣은 줄 수.
    """
    rows = bind.execute(sa.text(
        'SELECT e.id, e.order_id, e.payload, e.created_at, u.id AS uid, u.name AS uname, o.customer_name '
        'FROM order_events e JOIN orders o ON o.id = e.order_id LEFT JOIN users u ON u.id = e.created_by_user_id '
        f'WHERE e.event_type = :kind AND NOT EXISTS (SELECT 1 FROM {TABLE} d WHERE d.event_id = e.id) ORDER BY e.id'
    ), {'kind': EVENT_TYPE}).mappings().all()
    values = [{'order_id': r['order_id'], 'event_id': r['id'], 'reason': _reason_of(r['payload']),
               'customer_name': (r['customer_name'] or None) and str(r['customer_name'])[:120],
               'uid': r['uid'], 'uname': (r['uname'] or None) and str(r['uname'])[:120],
               'at': r['created_at']} for r in rows]
    values = [v for v in values if v['reason'] in REASONS]
    if values:
        bind.execute(sa.text(
            f'INSERT INTO {TABLE} (order_id, event_id, reason, customer_name, reported_by_user_id, reported_by_name, '
            'reported_at, updated_at) VALUES (:order_id, :event_id, :reason, :customer_name, :uid, :uname, :at, :at)'
        ), values)
    return len(values)


def upgrade() -> None:
    """① 표 → ② 옛 불량 사건 옮기기."""
    _create_table()
    backfill(op.get_bind())


def downgrade() -> None:
    """색인 → 표 지우기(쌓인 줄은 사라진다 — 사건 · 주문 안 기록은 남는다)."""
    for name, _column in reversed(INDEXES):
        op.drop_index(name, table_name=TABLE)
    op.drop_table(TABLE)
