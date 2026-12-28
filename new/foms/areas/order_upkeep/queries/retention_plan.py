"""오래된 휴지통 주문을 아주 지울 때 DB 를 읽고 지우는 곳.

표와 칸 이름은 모델에 적힌 것만 SQL 에 끼워 넣고, 값은 모두 따로 넘긴다.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlalchemy import text
from sqlalchemy.engine import Row, RowMapping
from sqlalchemy.orm import Session

from foms.core.db import Base
from foms.services.common.table_version_counter import mark_tables_dirty


def _referring_fks() -> list[tuple[str, str, str]]:
    """주문 번호를 가리키는 외래 키를 모두 ``(표, 칸, 주문을 지울 때 DB 가 하는 일)`` 로 모은다."""
    out: list[tuple[str, str, str]] = []
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            if fk.column.table.name == "orders" and fk.column.name == "id":
                out.append((table.name, fk.parent.name, (fk.ondelete or "").upper()))
    return out


def dependency_totals(session: Session, order_ids: list[int]) -> dict[str, int]:
    """이 주문들에 딸린 줄이 표마다 몇 줄인지 센다."""
    totals: dict[str, int] = {}
    if not order_ids:
        return totals
    for table, column, _ in sorted(_referring_fks()):
        n = session.execute(
            text(f"SELECT COUNT(*) FROM {table} WHERE {column} = ANY(:ids)"),
            {"ids": order_ids},
        ).scalar() or 0
        totals[f"{table}.{column}"] = int(n)
    return totals


def trashed_orders(session: Session) -> Sequence[Row]:
    """휴지통에 있는 주문의 ``(번호, 휴지통에 넣은 때)`` 를 번호 차례로 읽는다."""
    return session.execute(
        text("SELECT id, deleted_at FROM orders WHERE deleted_at IS NOT NULL ORDER BY id")
    ).all()


def order_row(session: Session, order_id: int) -> RowMapping | None:
    """주문 한 줄을 모든 칸 그대로 읽는다. 없으면 None."""
    return session.execute(
        text("SELECT * FROM orders WHERE id = :id"), {"id": order_id}
    ).mappings().one_or_none()


def attachment_rows(session: Session, order_id: int) -> Sequence[RowMapping]:
    """주문의 첨부 파일 줄을 번호 차례로 읽는다."""
    return session.execute(
        text(
            "SELECT id, storage_key, thumbnail_key, filename, file_type, category, "
            "file_size FROM order_attachments WHERE order_id = :id ORDER BY id"
        ),
        {"id": order_id},
    ).mappings().all()


def wait_for_lock(session: Session, name: str) -> None:
    """이름 붙은 잠금을 쥘 때까지 기다린다. 커밋하거나 되돌리면 저절로 풀린다."""
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": name})


def delete_for_good(
    session: Session, chunks: Iterable[list[int]], children: Sequence[tuple[str, str]], nullable: Sequence[tuple[str, str]],
) -> int:
    """주문과 딸린 줄을 묶음마다 지우고, 지운 주문 수를 돌려준다. 그 사이에 되살린 주문은 지우지 않는다.

    Args:
        chunks: 나눠서 지울 주문 번호들.
        children: 함께 지울 (표, 주문을 가리키는 칸).
        nullable: 줄은 남기고 주문을 가리키던 칸만 비울 (표, 칸).
    """
    # SQL 로 바로 지우면 표가 바뀐 것을 화면이 모른다. 커밋할 때 알리도록 표 이름을 적어 둔다.
    mark_tables_dirty(session, "orders", *(table for table, _column in children), *(table for table, _column in nullable))
    deleted = 0
    for ids in chunks:
        for table, column in children:
            session.execute(text(f"DELETE FROM {table} WHERE {column} = ANY(:ids)"), {"ids": ids})
        for table, column in nullable:
            session.execute(text(f"UPDATE {table} SET {column} = NULL WHERE {column} = ANY(:ids)"), {"ids": ids})
        deleted += session.execute(
            text("DELETE FROM orders WHERE id = ANY(:ids) AND deleted_at IS NOT NULL"), {"ids": ids}
        ).rowcount or 0
    return deleted
