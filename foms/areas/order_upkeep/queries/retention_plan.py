"""오래된 휴지통 주문을 아주 지울 때 DB 를 읽고 지우는 곳.

표와 칸 이름은 모델에 적힌 것만 SQL 에 끼워 넣고, 값은 모두 따로 넘긴다.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.engine import Row, RowMapping
from sqlalchemy.orm import Session

from foms.core.db import Base


def _referring_fks() -> list[tuple[str, str, str]]:
    """주문 번호를 가리키는 외래 키를 모두 ``(표, 칸, 주문을 지울 때 DB 가 하는 일)`` 로 모은다."""
    out: list[tuple[str, str, str]] = []
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            if fk.column.table.name == "orders" and fk.column.name == "id":
                out.append((table.name, fk.parent.name, (fk.ondelete or "").upper()))
    return out


def _dependency_totals(session: Session, order_ids: list[int]) -> dict[str, int]:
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


def delete_children(session: Session, table: str, column: str, order_ids: list[int]) -> None:
    """이 주문들에 딸린 줄을 지운다."""
    session.execute(text(f"DELETE FROM {table} WHERE {column} = ANY(:ids)"), {"ids": order_ids})


def unlink_orders(session: Session, table: str, column: str, order_ids: list[int]) -> None:
    """딸린 줄은 남기고 주문을 가리키던 칸만 비운다."""
    session.execute(
        text(f"UPDATE {table} SET {column} = NULL WHERE {column} = ANY(:ids)"), {"ids": order_ids}
    )


def delete_trashed_orders(session: Session, order_ids: list[int]) -> int:
    """이 가운데 아직 휴지통에 있는 주문만 지우고, 지운 수를 돌려준다."""
    return session.execute(
        text("DELETE FROM orders WHERE id = ANY(:ids) AND deleted_at IS NOT NULL"), {"ids": order_ids}
    ).rowcount or 0
