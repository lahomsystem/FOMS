"""짧은 낱말 검색은 주문 표의 검색용 칸 하나(``erp_search_text`` · ``erp_search_text_contact``)만 본다.

칸은 마이그레이션이 빈 채로 만들고, 트리거가 저장할 때 채우며, 옛 주문은
``tools/ops/backfill_erp_search_text.py`` 가 나눠 채운다. ``models.py`` 에는 선언하지 않는다. 코드가
마이그레이션보다 먼저 떠도 주문 화면이 죽지 않아야 해서, 검색 조건에서만 ``literal_column`` 으로 쓴다.

새 길은 아래가 모두 맞을 때만 탄다.

1. 환경변수 ``FOMS_SEARCH_SHORT_TERM_COLUMN`` 이 꺼져 있지 않다(기본 켜짐, ``0`` · ``false`` · ``off`` 면 옛 길).
2. PostgreSQL 이다.
3. 두 칸과 켜진 트리거가 있고 칸이 빈 주문이 하나도 없다. 다 채워지기 전에 타면 옛 주문이 검색에서 빠진다.
   확인 결과는 프로세스마다 기억하고, 다 채워졌다고 확인한 뒤에는 빈 줄을 다시 세지 않는다. 칸 · 트리거는
   되돌린 경우를 따라가려고 2분마다 다시 본다. 따로 연 연결로 확인하므로 실패해도 요청 트랜잭션은 멀쩡하다.
4. 낱말이 두 글자 이하이고 ``%`` · ``_`` · ``\\`` · 줄바꿈이 없다(값 사이를 건너 맞는 일을 막는다).
"""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import String, literal_column, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.sql import operators, visitors
from sqlalchemy.sql.elements import BooleanClauseList, ColumnClause

from foms.services.feature_flags import env_bool

__all__ = [
    "adaptable_scope_conds",
    "erp_search_text_clause",
    "reset_column_check_cache",
    "set_probe_engine",
    "short_term_column_available",
    "short_term_pattern",
]

logger = logging.getLogger("foms.services.erp_search_text_column")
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


class _Override:
    """시험이 따로 정한 확인용 엔진. 없으면 ``None``."""

    engine: Engine | None = None


_override = _Override()


def _probe_engine() -> Engine:
    """칸 확인에 쓸 엔진(시험이 따로 지정할 수 있다)."""
    if _override.engine is not None:
        return _override.engine
    from db import engine  # noqa: PLC0415 — 부를 때의 db.engine 을 써야 한다(바꿔 끼운 것까지)

    return engine


def set_probe_engine(engine: Engine | None) -> None:
    """시험용: 칸 확인에 쓸 엔진을 바꾸고 기억을 지운다(``None`` 이면 앱 엔진으로 복귀)."""
    _override.engine = engine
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
