"""오래된 휴지통 주문 가운데 아주 지울 것을 고르고 계획을 세운다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from db import Base


# --------------------------------------------------------------------------- #
# FK coverage (참조 무결성 fail-closed)
# --------------------------------------------------------------------------- #
def _referring_fks() -> list[tuple[str, str, str]]:
    """``orders.id`` 를 참조하는 모든 FK 를 ``(table, column, ondelete)`` 로 열거."""
    out: list[tuple[str, str, str]] = []
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            if fk.column.table.name == "orders" and fk.column.name == "id":
                out.append((table.name, fk.parent.name, (fk.ondelete or "").upper()))
    return out


def _dependency_totals(session: Session, order_ids: list[int]) -> dict[str, int]:
    """``orders.id`` 를 참조하는 각 FK 테이블의 대상 참조 수(참조 무결성 artifact)."""
    totals: dict[str, int] = {}
    if not order_ids:
        return totals
    for table, column, _ in sorted(_referring_fks()):
        # table/column 은 메타데이터 식별자(신뢰) — 값은 바인드 파라미터(주입 표면 0).
        n = session.execute(
            text(f"SELECT COUNT(*) FROM {table} WHERE {column} = ANY(:ids)"),
            {"ids": order_ids},
        ).scalar() or 0
        totals[f"{table}.{column}"] = int(n)
    return totals
