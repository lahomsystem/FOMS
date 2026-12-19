"""SEARCHTEXT-00: 짧은 낱말 검색용 칸 2개 — orders.erp_search_text · erp_search_text_contact

Revision ID: searchtext_00
Revises: notifoff_01
Create Date: 2026-12-19

설계 정본: ``docs/specs/2026-12-19-short-term-search_SPEC.md`` 5.2 · 3절 (나).

왜: 한두 글자 낱말은 trigram 이 하나도 안 나와 인덱스를 못 탄다. 지금 검색 조건(가지 19개)은 주문 한 건마다
``structured_data`` 를 13번 다시 풀어 로컬 4,000건에서 쿼리 하나가 0.6~0.7초다. 그 값들을 줄바꿈으로 이어 붙인
칸 하나를 미리 채워 두고 짧은 낱말은 그 칸 하나만 ILIKE 한다.

* ``erp_search_text`` — 주문 번호 · 고객 이름 · 전화 · 주소 · 품목 · 담당자(평평한 칸 6) + ERP 주문이면
  ``structured_data`` 경로 13개. ``erp_order_dashboard_search_predicate`` 의 기본 가지와 같은 값이다.
* ``erp_search_text_contact`` — 고객 이름 · 전화 · 주소 + 협력사 주문이면 주문자 이름 + ERP 주문이면 경로 4개.
  ``customer_contact_only=True``(주문 작업 큐)의 가지와 같은 값이다.

값이 NULL 이면 빈 글로 바꿔 이어 붙인다 — ILIKE ``%낱말%`` 은 빈 글에 맞지 않으므로 NULL 가지와 결과가 같다.
값 사이는 줄바꿈(``chr(10)``)이라, 낱말에 ``%`` · ``_`` · 줄바꿈이 없으면 값 사이를 건너 맞는 일이 없다
(앱 쪽이 그런 낱말은 옛 길로 보낸다).

주문 표를 멈추지 않게(2026-12-19 사장님 결정 "안 멈추는 방식"):

1. 빈 칸 두 개를 만든다 — 기본값이 없는 nullable 칸이라 표를 다시 쓰지 않고 카탈로그만 바뀐다(순식간).
   (처음 판은 GENERATED ... STORED 였는데, 그건 표 전체를 다시 쓰는 동안 주문 표를 잠가 4,000건에서 9초,
   10만 건이면 몇 분 동안 주문 화면이 멈춘다.)
2. 저장할 때 채우는 트리거를 단다(BEFORE INSERT OR UPDATE, 줄마다). 새 주문 · 고친 주문은 저장하는 순간 채워진다.
3. 옛 주문은 이 마이그레이션에서 채우지 않는다 — 한 트랜잭션에서 다 채우면 그동안 모든 주문 줄이 잠긴다.
   ``tools/ops/backfill_erp_search_text.py`` 가 짧은 묶음(묶음마다 커밋)으로 나눠 채운다. predeploy 가 마이그레이션
   바로 뒤에 한 번 부르고, 밤 cron 이 남은 것을 마저 채운다.
4. 앱은 칸 · 트리거가 있고 **빈 줄이 하나도 없을 때만** 새 길을 탄다(``foms/services/erp_search_text_column.py``).
   다 채워지기 전에는 지금처럼 옛 조건으로 찾으므로 결과가 빠지지 않는다.

잠금: 칸 만들기 · 트리거 달기는 잠깐 잠금을 잡는다. ``SET LOCAL lock_timeout`` 으로 잠금을 기다리는 시간에
한도를 둔다 — 오래 열린 트랜잭션 때문에 이 DDL 이 줄에 서면 그 뒤 모든 요청이 밀리므로, 한도를 넘기면
마이그레이션이 실패해(predeploy 실패 = 새 배포가 뜨지 않고 옛 버전이 계속 돈다) 한가할 때 다시 올릴 수 있다.

멱등: ``ADD COLUMN IF NOT EXISTS`` · ``CREATE OR REPLACE FUNCTION`` · ``DROP TRIGGER IF EXISTS`` — ``create_all`` 로
부트스트랩한 DB(models 에는 이 칸이 없다)에서도 왕복이 돈다. models.py 에는 이 칸을 선언하지 않는다(코드가
마이그레이션보다 먼저 떠도, 마이그레이션이 되돌려져도 주문 화면이 죽지 않게). 인덱스는 만들지 않는다(칸 하나를
훑는 값이 로컬 4,000건에서 13~16ms).

되돌리기: 트리거 · 함수 · 두 칸 지우기(표를 다시 쓰지 않는다). 칸이 없어도 앱은 옛 길로 돌아간다.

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
FUNCTION = 'orders_erp_search_text_fill'
TRIGGER = 'orders_erp_search_text_fill'
LOCK_TIMEOUT = '3s'

_SEP = " || chr(10) || "


def _sd(*keys: str, items0: bool = False, row: str = "") -> str:
    """``structured_data`` 의 ``->`` 사슬 + 끝 ``->>`` (앱 쪽 ``as_string()`` 식과 같은 모양, 인덱스 식과도 같다)."""
    *parents, leaf = keys
    expr = f"{row}structured_data"
    for key in parents:
        expr = f"({expr} -> '{key}')"
        if items0 and key == 'items':
            expr = f"({expr} -> 0)"
    return f"({expr} ->> '{leaf}')"


# 앱 쪽 ``erp_order_dashboard_search_predicate`` 의 순서 그대로(대조 시험이 같은 목록을 쓴다).
_FLAT_FULL = ("CAST({r}id AS text)", "{r}customer_name", "{r}phone", "{r}address", "{r}product", "{r}manager_name")
_SD_FULL = (
    (('parties', 'customer', 'name'), False),
    (('parties', 'customer', 'phone'), False),
    (('parties', 'manager', 'name'), False),
    (('parties', 'orderer', 'name'), False),
    (('parties', 'buyer', 'name'), False),
    (('parties', 'buyer', 'phone'), False),
    (('site', 'address_full'), False),
    (('site', 'address_main'), False),
    (('items', 'product_name'), True),
    (('items', 'name'), True),
    (('schedule', 'measurement', 'date'), False),
    (('schedule', 'measurement', 'time'), False),
    (('schedule', 'construction', 'date'), False),
)
_FLAT_CONTACT = ("{r}customer_name", "{r}phone", "{r}address")
_SD_CONTACT_PARTNER = ('parties', 'orderer', 'name')  # partner_org_id IS NOT NULL 일 때만
_SD_CONTACT = (
    ('parties', 'customer', 'name'),
    ('parties', 'customer', 'phone'),
    ('site', 'address_full'),
    ('site', 'address_main'),
)

# 표 칸 이름 그대로 쓴 식(대조 시험 · 나눠 채우기 UPDATE 가 쓴다).
FLAT_FULL = tuple(f.format(r="") for f in _FLAT_FULL)
SD_FULL = tuple(_sd(*keys, items0=items0) for keys, items0 in _SD_FULL)
FLAT_CONTACT = tuple(f.format(r="") for f in _FLAT_CONTACT)
SD_CONTACT_PARTNER = _sd(*_SD_CONTACT_PARTNER)
SD_CONTACT = tuple(_sd(*keys) for keys in _SD_CONTACT)


def _joined(parts: Sequence[str]) -> str:
    return _SEP.join(f"coalesce({part}, '')" for part in parts)


def full_expression(row: str = "") -> str:
    """``erp_search_text`` 값을 만드는 식(``row`` 가 ``NEW.`` 이면 트리거 안에서 쓰는 식)."""
    flat = _joined([f.format(r=row) for f in _FLAT_FULL])
    sd = _joined([_sd(*keys, items0=items0, row=row) for keys, items0 in _SD_FULL])
    return f"({flat} || chr(10) || CASE WHEN {row}is_erp_order IS TRUE THEN {sd} ELSE '' END)"


def contact_expression(row: str = "") -> str:
    """``erp_search_text_contact`` 값을 만드는 식."""
    flat = _joined([f.format(r=row) for f in _FLAT_CONTACT])
    partner = (
        f"CASE WHEN {row}partner_org_id IS NOT NULL "
        f"THEN coalesce({_sd(*_SD_CONTACT_PARTNER, row=row)}, '') ELSE '' END"
    )
    erp = f"CASE WHEN {row}is_erp_order IS TRUE THEN {_joined([_sd(*k, row=row) for k in _SD_CONTACT])} ELSE '' END"
    return f"({flat} || chr(10) || {partner} || chr(10) || {erp})"


def add_columns_sql() -> str:
    """빈 칸 두 개를 만드는 DDL(멱등, 표를 다시 쓰지 않는다)."""
    return (
        f"ALTER TABLE {TABLE} "
        f"ADD COLUMN IF NOT EXISTS {COLUMN_FULL} text, "
        f"ADD COLUMN IF NOT EXISTS {COLUMN_CONTACT} text"
    )


def create_function_sql() -> str:
    """저장할 때 두 칸을 채우는 트리거 함수(멱등)."""
    return (
        f"CREATE OR REPLACE FUNCTION {FUNCTION}() RETURNS trigger LANGUAGE plpgsql AS $fn$\n"
        "BEGIN\n"
        f"  NEW.{COLUMN_FULL} := {full_expression('NEW.')};\n"
        f"  NEW.{COLUMN_CONTACT} := {contact_expression('NEW.')};\n"
        "  RETURN NEW;\n"
        "END\n"
        "$fn$"
    )


def drop_trigger_sql() -> str:
    return f"DROP TRIGGER IF EXISTS {TRIGGER} ON {TABLE}"


def create_trigger_sql() -> str:
    return (
        f"CREATE TRIGGER {TRIGGER} BEFORE INSERT OR UPDATE ON {TABLE} "
        f"FOR EACH ROW EXECUTE FUNCTION {FUNCTION}()"
    )


def backfill_batch_sql() -> str:
    """빈 줄을 ``:batch`` 건만 채우는 UPDATE(나눠 채우기가 묶음마다 부른다, 돌려주는 줄 = 채운 id).

    ``SKIP LOCKED`` — 사람이 지금 고치는 주문은 건너뛰고 다음 묶음에서 채운다(그 저장도 트리거가 채운다).
    """
    return (
        f"UPDATE {TABLE} SET {COLUMN_FULL} = {full_expression()}, {COLUMN_CONTACT} = {contact_expression()} "
        f"WHERE id IN (SELECT id FROM {TABLE} WHERE {COLUMN_FULL} IS NULL OR {COLUMN_CONTACT} IS NULL "
        "ORDER BY id LIMIT :batch FOR UPDATE SKIP LOCKED) RETURNING id"
    )


def drop_columns_sql() -> str:
    """두 칸을 지우는 DDL(멱등)."""
    return f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS {COLUMN_FULL}, DROP COLUMN IF EXISTS {COLUMN_CONTACT}"


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == 'postgresql'


def upgrade() -> None:
    """빈 칸 두 개 + 저장할 때 채우는 트리거(PostgreSQL 만 — SQLite 시험 레인에는 만들지 않는다).

    옛 주문 채우기는 여기서 하지 않는다(위 설명 3).
    """
    if not _is_postgres():
        return
    op.execute(sa.text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    op.execute(sa.text(add_columns_sql()))
    op.execute(sa.text(create_function_sql()))
    op.execute(sa.text(drop_trigger_sql()))
    op.execute(sa.text(create_trigger_sql()))


def downgrade() -> None:
    """트리거 · 함수 · 두 칸을 지운다."""
    if not _is_postgres():
        return
    op.execute(sa.text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    op.execute(sa.text(drop_trigger_sql()))
    op.execute(sa.text(f"DROP FUNCTION IF EXISTS {FUNCTION}()"))
    op.execute(sa.text(drop_columns_sql()))
