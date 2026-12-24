"""INSTPAY-03: 설치 시공비 줄 입력 종류에 TICK(회계 체크) — 종류 제약 · 열쇠 제약 · 부분 유일 색인

Revision ID: instpay_03
Revises: menuchoice_01
Create Date: 2026-12-22

정산 > 설치 시공비 > 기사님 세부 창의 품목 줄마다 회계팀이 체크를 남긴다. 체크는 금액 0 인 ``installer_pay_entries`` 행
(``kind = 'TICK'``)이고, 줄은 ``work_date`` · ``worker_key`` · ``order_id`` · ``item_ref`` 로 가린다. 체크를 풀면 행을
지우지 않고 ``voided_at`` · ``voided_by_user_id`` 를 채운다(누가 체크했고 누가 풀었는지가 남는다).

upgrade(코드보다 먼저 도는 predeploy — 옛 코드는 TICK 을 만들지 않고, 줄 입력을 읽을 때 모르는 종류는 건너뛴다):
  - 종류 제약(``ck_installer_pay_entries_kind``)에 ``TICK`` 을 더한다(지우고 다시 만든다 — 칸은 더하지 않는다).
  - 열쇠 제약(``ck_installer_pay_entries_tick_ref``): TICK 은 주문 · 품목 · 기사님이 비면 안 된다(빈 칸은 유일 색인을 비껴간다).
  - 부분 유일 색인(``uq_installer_pay_entries_tick``): 한 줄에 살아 있는 체크는 하나뿐. 표에 TICK 행이 없을 때 만드니 잠금이 짧다.
  PostgreSQL 은 ALTER, SQLite 는 batch_alter_table(표를 다시 짓는다).

downgrade = 색인을 지우고 TICK 행을 지운 뒤 열쇠 제약을 빼고 옛 종류 제약을 되살린다(체크 기록은 사라진다 — 무손실 아님).
마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다. DDL 은 models.py 의 ``InstallerPayEntry`` 와 같다
(server_default 없음 — 칸을 더하지 않는다).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'instpay_03'
down_revision: Union[str, None] = 'menuchoice_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ENTRIES = 'installer_pay_entries'
KIND_CHECK = 'ck_installer_pay_entries_kind'
TICK_REF_CHECK = 'ck_installer_pay_entries_tick_ref'
TICK_INDEX = 'uq_installer_pay_entries_tick'
OLD_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE')"
NEW_KINDS = "kind IN ('EXTRA','OVERRIDE','DISMISS','AS_VISIT','WORKER','CATEGORY','ADVANCE','TICK')"
TICK_REF = "kind <> 'TICK' OR (order_id IS NOT NULL AND item_ref IS NOT NULL AND worker_key IS NOT NULL)"
TICK_WHERE = sa.text("kind = 'TICK' AND voided_at IS NULL")


def upgrade() -> None:
    """종류 제약에 TICK 을 더하고, 열쇠 제약과 살아 있는 체크 하나뿐 색인을 만든다."""
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(NEW_KINDS))
        batch.create_check_constraint(TICK_REF_CHECK, sa.text(TICK_REF))
    op.create_index(TICK_INDEX, ENTRIES, ['work_date', 'worker_key', 'order_id', 'item_ref'], unique=True,
                    postgresql_where=TICK_WHERE, sqlite_where=TICK_WHERE)


def downgrade() -> None:
    """색인을 지우고 TICK 행을 지운 뒤, 열쇠 제약을 빼고 옛 종류 제약으로 되돌린다."""
    op.drop_index(TICK_INDEX, table_name=ENTRIES)
    op.execute(sa.text(f"DELETE FROM {ENTRIES} WHERE kind = 'TICK'"))
    with op.batch_alter_table(ENTRIES) as batch:
        batch.drop_constraint(TICK_REF_CHECK, type_='check')
        batch.drop_constraint(KIND_CHECK, type_='check')
        batch.create_check_constraint(KIND_CHECK, sa.text(OLD_KINDS))
