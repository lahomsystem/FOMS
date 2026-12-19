"""짧은 낱말 검색용 칸(``orders.erp_search_text`` · ``erp_search_text_contact``) 쓰기 도우미.

설계 정본: ``docs/specs/2026-12-19-short-term-search_SPEC.md`` (나). 칸은 마이그레이션 ``searchtext_00`` 이
빈 칸으로 만들고 트리거가 저장할 때 채운다. 옛 주문은 ``tools/ops/backfill_erp_search_text.py`` 가 나눠 채운다.
``models.py`` 에는 선언하지 않는다 — 코드가 마이그레이션보다 먼저 떠도 주문 화면이 죽지 않아야 해서, ORM 이
주문을 읽고 쓸 때 이 칸을 건드리지 않고 검색 조건에서만 ``literal_column`` 으로 쓴다.

새 길을 타는 조건(전부 맞아야 한다):

1. 환경변수 ``FOMS_SEARCH_SHORT_TERM_COLUMN`` 이 꺼져 있지 않다(기본 켜짐, ``0`` · ``false`` · ``off`` 면 옛 길).
2. PostgreSQL 이다.
3. 두 칸과 채우는 트리거가 실제로 있고(트리거가 꺼져 있지 않고), 칸이 빈 주문이 하나도 없다 — 프로세스마다 처음
   한 번 확인해 기억한다. 아니거나 확인이 실패하면 몇 분 뒤 다시 확인하고 그동안은 옛 길(다 채워지기 전에 새 길을
   타면 옛 주문이 검색에서 빠진다). 다 채워졌다고 한 번 확인되면 빈 줄 세기는 다시 하지 않는다(트리거가 새 줄을
   채우므로) — 칸 · 트리거가 있는지만 2분마다 다시 본다(되돌린 경우를 따라가기 위해 — 되돌리기 전에 환경변수를
   ``0`` 으로 두고 재배포하면 그 2분 동안의 500 도 없다). 확인은 따로 연 연결 하나로 하므로 요청마다 쿼리가
   늘지 않고, 실패해도 요청 트랜잭션을 망가뜨리지 않는다.
4. 낱말이 짧다(두 글자 이하) 그리고 ``%`` · ``_`` · ``\\`` · 줄바꿈이 없다(값 사이를 건너 맞는 일을 막는다).
"""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import String, literal_column, text
from sqlalchemy.sql import operators, visitors
from sqlalchemy.sql.elements import BooleanClauseList, ColumnClause
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from foms.services.feature_flags import env_bool

logger = logging.getLogger(__name__)

ENV_FLAG = "FOMS_SEARCH_SHORT_TERM_COLUMN"
SHORT_TERM_MAX_LEN = 2
COLUMN_FULL = "erp_search_text"
COLUMN_CONTACT = "erp_search_text_contact"

#: 칸이 있다고 확인된 뒤 다시 보기까지(초) / 없거나 확인이 실패한 뒤 다시 보기까지(초).
POSITIVE_TTL_SECONDS = 120.0
NEGATIVE_TTL_SECONDS = 180.0

_UNSAFE_TERM_CHARS = frozenset("%_\\\n\r")
_PROBE_SQL = text(
    "SELECT "
    "(SELECT count(*) FROM pg_attribute "
    " WHERE attrelid = to_regclass('orders') AND attnum > 0 AND NOT attisdropped "
    " AND attname IN ('erp_search_text', 'erp_search_text_contact')), "
    "EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = to_regclass('orders') "
    " AND tgname = 'orders_erp_search_text_fill' AND tgenabled <> 'D')"
)
_UNFILLED_SQL = text(
    "SELECT EXISTS (SELECT 1 FROM orders WHERE erp_search_text IS NULL OR erp_search_text_contact IS NULL)"
)

_state: dict[str, Any] = {"engine": None, "ok": False, "filled": False, "checked_at": None}
_probe_engine_override: Engine | None = None


def _probe_engine() -> Engine:
    """칸 확인에 쓸 엔진(시험이 따로 지정할 수 있다)."""
    if _probe_engine_override is not None:
        return _probe_engine_override
    from db import engine

    return engine


def set_probe_engine(engine: Engine | None) -> None:
    """시험용: 칸 확인에 쓸 엔진을 바꾸고 기억을 지운다(``None`` 이면 앱 엔진으로 복귀)."""
    global _probe_engine_override
    _probe_engine_override = engine
    reset_column_check_cache()


def reset_column_check_cache() -> None:
    """시험용: 칸이 있는지 기억한 것을 지운다."""
    _state.update(engine=None, ok=False, filled=False, checked_at=None)


def _columns_ready(engine: Engine, *, known_filled: bool) -> tuple[bool, bool]:
    """칸 · 트리거가 있고 다 채워졌는지 따로 연 연결로 본다. 돌려주는 값: (새 길 가능, 다 채워짐).

    ``known_filled`` 면 빈 줄 세기(표 한 번 훑기)는 건너뛴다. 실패하면 ``(False, known_filled)``(옛 길).
    """
    try:
        with engine.connect() as conn, conn.begin():
            conn.execute(text("SET LOCAL statement_timeout = '5s'"))
            columns, trigger_on = conn.execute(_PROBE_SQL).one()
            if int(columns or 0) != 2 or not trigger_on:
                return False, False
            if known_filled:
                return True, True
            unfilled = bool(conn.execute(_UNFILLED_SQL).scalar())
            return (not unfilled), (not unfilled)
    except SQLAlchemyError:
        logger.warning("검색용 칸 확인 실패 — 옛 검색 조건으로 간다", exc_info=True)
        return False, known_filled


def short_term_column_available() -> bool:
    """새 길을 탈 수 있는가(환경변수 · PostgreSQL · 칸 · 트리거 있음 · 다 채워짐). 확인 결과는 기억해 둔다."""
    if not env_bool(ENV_FLAG, True):
        return False
    engine = _probe_engine()
    if engine.dialect.name != "postgresql":
        return False
    now = time.monotonic()
    checked_at = _state["checked_at"]
    ttl = POSITIVE_TTL_SECONDS if _state["ok"] else NEGATIVE_TTL_SECONDS
    if _state["engine"] is engine and checked_at is not None and now - checked_at < ttl:
        return bool(_state["ok"])
    known_filled = bool(_state["filled"]) and _state["engine"] is engine
    ok, filled = _columns_ready(engine, known_filled=known_filled)
    _state.update(engine=engine, ok=ok, filled=filled, checked_at=now)
    return ok


def short_term_pattern(search_term: str) -> str | None:
    """``%낱말%`` 패턴에서 새 길을 탈 수 있는 짧은 낱말만 돌려준다(아니면 ``None``)."""
    text_ = search_term or ""
    if len(text_) < 3 or not (text_.startswith("%") and text_.endswith("%")):
        return None
    inner = text_[1:-1]
    if not 1 <= len(inner) <= SHORT_TERM_MAX_LEN or _UNSAFE_TERM_CHARS & set(inner):
        return None
    return inner


def erp_search_text_clause(search_term: str, *, customer_contact_only: bool = False) -> Any | None:
    """짧은 낱말이면 칸 하나에 대한 ``ILIKE`` 술어, 새 길을 못 타면 ``None``.

    Args:
        search_term: ``%{q}%`` ILIKE 패턴.
        customer_contact_only: True 면 고객 이름 · 전화 · 주소 칸(``erp_search_text_contact``).

    Returns:
        SQLAlchemy 술어 또는 ``None``(옛 가지 19개 조건을 쓴다).
    """
    if short_term_pattern(search_term) is None or not short_term_column_available():
        return None
    name = COLUMN_CONTACT if customer_contact_only else COLUMN_FULL
    # 검색 조건은 늘 ``orders`` 표(Order)를 FROM 에 둔 쿼리에서 쓰이므로 표 이름으로 묶는다.
    return literal_column(f"orders.{name}", String).ilike(search_term)


def _mentions_search_column(clause: Any) -> bool:
    for el in visitors.iterate(clause):
        if isinstance(el, ColumnClause) and el.is_literal and el.name.startswith(f"orders.{COLUMN_FULL}"):
            return True
    return False


def adaptable_scope_conds(scope_conds: list[Any]) -> list[Any]:
    """'내 것' 별칭(``orders_mine``)으로 옮겨도 되는 범위 술어만 남긴다.

    검색 칸 술어는 ``literal_column("orders.…")`` 이라 ``ClauseAdapter`` 가 별칭으로 옮기지 못한다.
    그대로 두면 안쪽 UNION 이 바깥 ``orders`` 줄을 보게 되어 줄마다 다시 돈다(4,000건에서 40초 넘게).
    ``AND`` 로 묶인 조각을 펴서 그 술어가 든 조각만 뺀다 — 범위는 좁히기일 뿐이고 바깥 쿼리에
    같은 조건이 그대로 남으므로 결과는 같다.
    """
    out: list[Any] = []
    stack = [s for s in reversed(scope_conds) if s is not None]
    while stack:
        cur = stack.pop()
        if isinstance(cur, BooleanClauseList) and cur.operator is operators.and_:
            stack.extend(reversed(list(cur.clauses)))
        elif not _mentions_search_column(cur):
            out.append(cur)
    return out
