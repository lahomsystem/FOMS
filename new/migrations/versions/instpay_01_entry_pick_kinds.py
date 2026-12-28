"""INSTPAY-01: 설치 시공비 줄 입력 — 시공자 정하기(``WORKER``) · 분류 정하기(``CATEGORY``) 종류

Revision ID: instpay_01_entry_pick_kinds
Revises: instpay_00_installer_pay_tables
Create Date: 2026-12-09

설계 정본: ``docs/specs/2026-12-09-installer-pay_SPEC.md`` §5.1.9 · §5.2.3.

확인 필요의 '시공자 없음' · '분류를 못 찾음' 카드에서 그 품목 하나만 시공자 · 분류를 정한다. 주문 원본(structured_data)은
건드리지 않고 시공비 셈에만 쓰는 줄 입력으로 남긴다. 정한 기사님 이름 목록 · 분류는 ``snapshot`` 에 둔다.

* ``ck_installer_pay_entries_kind`` — 받는 종류에 ``WORKER`` · ``CATEGORY`` 를 더한다(지우고 다시 만든다).
* ``ck_installer_pay_entries_pick_ref`` — 두 종류는 주문 · 품목이 꼭 있다(비면 유일 색인을 비껴간다).
* ``uq_installer_pay_entries_worker_pick`` · ``uq_installer_pay_entries_category_pick`` — (날, 주문, 품목)마다 살아 있는
  것은 하나뿐(부분 유일 색인).

칸은 더하지 않는다. ``downgrade()`` 는 만든 역순으로 지우고, 두 종류의 행을 지운 뒤 옛 종류 제약을 되살린다(정한 시공자 ·
분류 기록은 사라진다 — 무손실 아님). DDL 은 models.py ``InstallerPayEntry`` 와 같다. 상수 동결 원칙에 따라 models 를
import 하지 않는다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'instpay_01_entry_pick_kinds'
down_revision: Union[str, None] = 'instpay_00_installer_pay_tables'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = 'installer_pay_entries'
KIND_CHECK = 'ck_installer_pay_entries_kind'
OLD_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT')"
NEW_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY')"
PICK_REF_CHECK = 'ck_installer_pay_entries_pick_ref'
PICK_REF = "kind NOT IN ('WORKER','CATEGORY') OR (order_id IS NOT NULL AND item_ref IS NOT NULL)"

#: (색인 이름, 칸, 조건) — 순서 = upgrade 순서.
UNIQUE_INDEXES: tuple[tuple[str, list[str], str], ...] = (
    ('uq_installer_pay_entries_worker_pick', ['work_date', 'order_id', 'item_ref'],
     "kind = 'WORKER' AND voided_at IS NULL"),
    ('uq_installer_pay_entries_category_pick', ['work_date', 'order_id', 'item_ref'],
     "kind = 'CATEGORY' AND voided_at IS NULL"),
)


def upgrade() -> None:
    """종류 제약을 넓히고, 품목 칸 제약과 부분 유일 색인 둘을 더한다."""
    op.drop_constraint(KIND_CHECK, TABLE, type_='check')
    op.create_check_constraint(KIND_CHECK, TABLE, NEW_KINDS)
    op.create_check_constraint(PICK_REF_CHECK, TABLE, PICK_REF)
    for name, columns, where in UNIQUE_INDEXES:
        where_sql = sa.text(where)
        op.create_index(name, TABLE, columns, unique=True, postgresql_where=where_sql, sqlite_where=where_sql)


def downgrade() -> None:
    """만든 역순 — 색인 → 품목 칸 제약 → 두 종류 행 지우기 → 옛 종류 제약."""
    for name, _columns, _where in reversed(UNIQUE_INDEXES):
        op.drop_index(name, table_name=TABLE)
    op.drop_constraint(PICK_REF_CHECK, TABLE, type_='check')
    op.execute(sa.text(f"DELETE FROM {TABLE} WHERE kind IN ('WORKER','CATEGORY')"))
    op.drop_constraint(KIND_CHECK, TABLE, type_='check')
    op.create_check_constraint(KIND_CHECK, TABLE, OLD_KINDS)
