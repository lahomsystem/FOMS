"""SEARCHTEXT-00: 짧은 낱말 검색용 칸 2개 — orders.erp_search_text · erp_search_text_contact

Revision ID: searchtext_00
Revises: notifoff_01
Create Date: 2026-12-19

설계 정본: ``docs/specs/2026-12-19-short-term-search_SPEC.md`` 5.2 · 3절 (나).

왜: 한두 글자 낱말은 trigram 이 하나도 안 나와 인덱스를 못 탄다. 지금 검색 조건(가지 19개)은 주문 한 건마다
``structured_data`` 를 13번 다시 풀어 로컬 4,000건에서 쿼리 하나가 0.6~0.7초다. 그 값들을 줄바꿈으로 이어 붙인
칸 하나를 DB 가 스스로 채워 두고(GENERATED ALWAYS AS ... STORED) 짧은 낱말은 그 칸 하나만 ILIKE 한다.

* ``erp_search_text`` — 주문 번호 · 고객 이름 · 전화 · 주소 · 품목 · 담당자(평평한 칸 6) + ERP 주문이면
  ``structured_data`` 경로 13개. ``erp_order_dashboard_search_predicate`` 의 기본 가지와 같은 값이다.
* ``erp_search_text_contact`` — 고객 이름 · 전화 · 주소 + 협력사 주문이면 주문자 이름 + ERP 주문이면 경로 4개.
  ``customer_contact_only=True``(주문 작업 큐)의 가지와 같은 값이다. 설계서에는 협력사 주문자 이름이 빠져 있었으나
  지금 조건에 그 가지가 있어(``partner_org_id IS NOT NULL``) 빼면 결과가 달라지므로 넣었다.

식은 IMMUTABLE 이어야 한다(generated column 조건): ``coalesce`` · ``||`` · ``chr`` · ``CASE`` · ``->`` · ``->>`` ·
``CAST(int AS text)`` 만 쓴다(``concat_ws`` 는 STABLE 이라 못 쓴다). 값이 NULL 이면 빈 글로 바꿔 이어 붙인다 —
ILIKE ``%낱말%`` 은 빈 글에 맞지 않으므로 NULL 가지와 결과가 같다. 값 사이는 줄바꿈(``chr(10)``)이라, 낱말에
``%`` · ``_`` · 줄바꿈이 없으면 값 사이를 건너 맞는 일이 없다(앱 쪽이 그런 낱말은 옛 길로 보낸다).

잠금: 두 칸을 한 번의 ``ALTER TABLE`` 로 만든다(표를 한 번만 다시 쓴다). 표를 다시 쓰는 동안 ACCESS EXCLUSIVE
잠금이 걸린다(로컬 4,000건 · 인덱스 50개에서 9초 안팎). 그래서 ``SET LOCAL lock_timeout`` 으로 잠금을 기다리는
시간에 한도를 둔다 — 오래 열린 트랜잭션 때문에 이 DDL 이 줄에 서면 그 뒤 모든 요청이 밀리므로, 한도를 넘기면
마이그레이션이 실패해(predeploy 실패 = 새 배포가 뜨지 않고 옛 버전이 계속 돈다) 한가할 때 다시 올릴 수 있다.
다중 replica 의 동시 실행은 ``migrations/env.py`` 의 세션 advisory lock 이 직렬화한다.

멱등: ``ADD COLUMN IF NOT EXISTS`` · ``DROP COLUMN IF EXISTS`` — ``create_all`` 로 부트스트랩한 DB(models 에는
이 칸이 없다)에서도 왕복이 돈다. models.py 에는 이 칸을 선언하지 않는다(코드가 마이그레이션보다 먼저 떠도,
마이그레이션이 되돌려져도 주문 화면이 죽지 않게 — 앱은 칸이 있을 때만 ``foms/services/erp_search_text_column.py`` 를 통해 쓴다).
인덱스는 만들지 않는다(칸 하나를 훑는 값이 로컬 4,000건에서 13~16ms. 주문이 크게 늘면 그때 trigram 을 얹는다).

되돌리기: 두 칸 지우기(표를 다시 쓰지 않는다). 칸이 없어도 앱은 옛 길로 돌아간다.

마이그레이션 상수 동결 원칙에 따라 ``models`` 를 import 하지 않는다.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'searchtext_00'
down_revision: Union[str, None] = 'notifoff_01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLE = 'orders'
COLUMN_FULL = 'erp_search_text'
COLUMN_CONTACT = 'erp_search_text_contact'
LOCK_TIMEOUT = '3s'

_SEP = " || chr(10) || "


def _sd(*keys: str, items0: bool = False) -> str:
    """``structured_data`` 의 ``->`` 사슬 + 끝 ``->>`` (앱 쪽 ``as_string()`` 식과 같은 모양, 인덱스 식과도 같다)."""
    *parents, leaf = keys
    expr = "structured_data"
    for key in parents:
        expr = f"({expr} -> '{key}')"
        if items0 and key == 'items':
            expr = f"({expr} -> 0)"
    return f"({expr} ->> '{leaf}')"


# 앱 쪽 ``erp_order_dashboard_search_predicate`` 의 순서 그대로(대조 시험이 같은 목록을 쓴다).
FLAT_FULL = ("CAST(id AS text)", "customer_name", "phone", "address", "product", "manager_name")
SD_FULL = (
    _sd('parties', 'customer', 'name'),
    _sd('parties', 'customer', 'phone'),
    _sd('parties', 'manager', 'name'),
    _sd('parties', 'orderer', 'name'),
    _sd('parties', 'buyer', 'name'),
    _sd('parties', 'buyer', 'phone'),
    _sd('site', 'address_full'),
    _sd('site', 'address_main'),
    _sd('items', 'product_name', items0=True),
    _sd('items', 'name', items0=True),
    _sd('schedule', 'measurement', 'date'),
    _sd('schedule', 'measurement', 'time'),
    _sd('schedule', 'construction', 'date'),
)
FLAT_CONTACT = ("customer_name", "phone", "address")
SD_CONTACT_PARTNER = _sd('parties', 'orderer', 'name')  # partner_org_id IS NOT NULL 일 때만
SD_CONTACT = (
    _sd('parties', 'customer', 'name'),
    _sd('parties', 'customer', 'phone'),
    _sd('site', 'address_full'),
    _sd('site', 'address_main'),
)


def _joined(parts: Sequence[str]) -> str:
    return _SEP.join(f"coalesce({part}, '')" for part in parts)


def full_expression() -> str:
    """``erp_search_text`` 의 생성 식."""
    return f"({_joined(FLAT_FULL)} || chr(10) || CASE WHEN is_erp_order IS TRUE THEN {_joined(SD_FULL)} ELSE '' END)"


def contact_expression() -> str:
    """``erp_search_text_contact`` 의 생성 식."""
    partner = f"CASE WHEN partner_org_id IS NOT NULL THEN coalesce({SD_CONTACT_PARTNER}, '') ELSE '' END"
    erp = f"CASE WHEN is_erp_order IS TRUE THEN {_joined(SD_CONTACT)} ELSE '' END"
    return f"({_joined(FLAT_CONTACT)} || chr(10) || {partner} || chr(10) || {erp})"


def add_columns_sql() -> str:
    """두 칸을 한 번에 만드는 DDL(멱등)."""
    return (
        f"ALTER TABLE {TABLE} "
        f"ADD COLUMN IF NOT EXISTS {COLUMN_FULL} text GENERATED ALWAYS AS ({full_expression()}) STORED, "
        f"ADD COLUMN IF NOT EXISTS {COLUMN_CONTACT} text GENERATED ALWAYS AS ({contact_expression()}) STORED"
    )


def drop_columns_sql() -> str:
    """두 칸을 지우는 DDL(멱등)."""
    return f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS {COLUMN_FULL}, DROP COLUMN IF EXISTS {COLUMN_CONTACT}"


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == 'postgresql'


def upgrade() -> None:
    """검색용 칸 두 개를 만든다(PostgreSQL 만 — SQLite 시험 레인에는 만들지 않는다)."""
    if not _is_postgres():
        return
    op.execute(sa.text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    op.execute(sa.text(add_columns_sql()))


def downgrade() -> None:
    """검색용 칸 두 개를 지운다."""
    if not _is_postgres():
        return
    op.execute(sa.text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    op.execute(sa.text(drop_columns_sql()))
